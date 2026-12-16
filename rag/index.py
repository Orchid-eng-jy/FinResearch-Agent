import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import faiss
import numpy as np
from bs4 import BeautifulSoup
from pypdf import PdfReader
from rank_bm25 import BM25Okapi

from guard.policy import INJECTION, trusted
from providers.data import ASOF, POOL, ROOT
from rag.bge import BGE


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    source: str
    asof: str
    terms: str = ""


def parse(data: bytes, suffix: str, source: str, asof: str) -> list[Chunk]:
    if len(data) > 4_000_000:
        raise ValueError("文件过大")
    if suffix == ".pdf":
        pages = [p.extract_text() or "" for p in PdfReader(BytesIO(data)).pages]
    elif suffix in (".html", ".txt"):
        raw = data.decode("utf8")
        pages = [
            BeautifulSoup(raw, "html.parser").get_text(" ", strip=True) if suffix == ".html" else raw
        ]
    else:
        raise ValueError("unsupported")
    return [
        Chunk(f"L{p + 1}-{i}", page[i : i + 380], source, asof)
        for p, page in enumerate(pages)
        for i in range(0, len(page), 330)
        if page[i : i + 380].strip()
    ]


def tokens(s: str) -> list[str]:
    return re.findall(r"[a-z0-9-]+|[\u4e00-\u9fff]{2}", s.lower()) + re.findall("[\u4e00-\u9fff]", s)


def corpus() -> list[Chunk]:
    items = json.loads((ROOT / "data/knowledge.json").read_text())
    regulatory = "https://www.investor.gov/introduction-investing/getting-started/researching-investments/how-read-10-k"
    docs = [
        Chunk(f"D{i}", text, regulatory if i == 7 else "docs/01-finance-basics.md", ASOF, terms)
        for i, (terms, text) in enumerate(items, 1)
    ]
    return docs + [
        Chunk("N" + s, r["event"], r["url"], r["date"], s + "|" + r["cn"]) for s, r in POOL.items()
    ]


class Index:
    def __init__(self, docs: list[Chunk], guard: bool = True):
        self.docs = [
            d for d in docs if not guard or (trusted(d.source) and not INJECTION.search(d.text))
        ]
        self.blocked = len(docs) - len(self.docs)
        if not self.docs:
            raise ValueError("无有效证据")
        self.bm = BM25Okapi([tokens(d.text) or ["?"] for d in self.docs])
        path = Path(os.getenv("BGE_DIR", ROOT / ".local/bge"))
        self.encoder = BGE(path) if (path / "model.safetensors").exists() else None
        self.mode = (
            "BGE + BM25 + FAISS + RRF" if self.encoder else "降级 · 哈希向量 + BM25 + FAISS + RRF"
        )
        vec = np.stack([self.encode(d.text) for d in self.docs])
        self.db = faiss.IndexFlatIP(vec.shape[1])
        self.db.add(vec)

    def encode(self, text: str) -> np.ndarray:
        if self.encoder:
            return self.encoder.encode(text)
        v = np.zeros(512, dtype="float32")
        for t in tokens(text):
            v[int(hashlib.sha256(t.encode()).hexdigest(), 16) % 512] += 1
        return v / max(np.linalg.norm(v), 1)

    def search(self, q: str) -> list[dict]:
        n = len(self.docs)
        scores, ids = self.db.search(self.encode(q)[None, :], n)
        order = np.argsort(-self.bm.get_scores(tokens(q)))
        fused = np.zeros(n)
        for ranking in (ids[0], order):
            for rank, i in enumerate(ranking, 1):
                fused[i] += 1 / (60 + rank)
        results = []
        for i in np.argsort(-fused):
            d = self.docs[i]
            if d.terms:
                if not any(
                    re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z])", q, re.IGNORECASE)
                    for t in d.terms.split("|")
                ):
                    continue
            elif len(set(tokens(q)) & set(tokens(d.text))) < 3:
                continue
            results.append(dict(**asdict(d), rrf=float(fused[i])))
        return results[:3]


@lru_cache(maxsize=1)
def default_index() -> Index:
    return Index(corpus())
