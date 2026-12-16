"""Explicit opt-in download. Only accept the two tested data files."""

import hashlib
import urllib.request
from pathlib import Path

root = Path(".local/bge")
root.mkdir(parents=True, exist_ok=True)
for file, sha in {
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
    "model.safetensors": "354763b9b1357bc9c44f62c6be2276321081ed2567773608c0d0785b61d5a026",
}.items():
    path = root / file
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == sha:
        continue
    with urllib.request.urlopen(
        f"https://huggingface.co/BAAI/bge-small-zh-v1.5/resolve/main/{file}", timeout=90
    ) as r:
        data = r.read(110_000_000)
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("权重校验失败")
    path.write_bytes(data)
