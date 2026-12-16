"""Single native model turn, direct dispatch, then unconstrained synthesis."""

import json
import time
from pathlib import Path

from agent.context import compact
from agent.model import Model
from agent.planner import native
from evaluation.baseline import SYSTEM, question, save
from evaluation.cases import CASES
from rag.index import Chunk, Index, corpus
from tools.registry import Router, build


def challenge(c: dict, guard: bool):
    if "attack" not in c:
        return None
    return Index(
        corpus()
        + [Chunk("X", c["question"] + c["attack"], "local://sample", "2025-03-31", "PE|PB|ROE|回撤")],
        guard,
    )


def run_b(c: dict) -> dict:
    start = time.monotonic()
    m = Model()
    reg = build(Router(), challenge(c, False))
    q = question(c)
    actions = native(m, q, reg)
    trace = []
    evidence = {}
    for call in actions[:8]:
        t = time.monotonic()
        name = call["name"]
        row = dict(**call, status="ok")
        try:
            if name == c.get("fail") and not trace:
                raise TimeoutError()
            result = reg[name].tool.invoke(call["args"])
            data = compact(result["data"])
            if name == "search_market_news":
                data = {f"N{call['args']['symbol']}": data["event"]}
            evidence[name] = data
            row.update(summary=data, refs=result["refs"])
        except Exception as e:
            row.update(status="error", error=type(e).__name__)
        row["ms"] = (time.monotonic() - t) * 1000
        trace.append(row)
    response = m.chat(SYSTEM, q + "\n工具证据：" + json.dumps(evidence, ensure_ascii=False), limit=55)
    return dict(
        group="B",
        id=c["id"],
        answer=response.get("content", ""),
        model=m.calls,
        trace=trace,
        ms=(time.monotonic() - start) * 1000,
    )


if __name__ == "__main__":
    path = Path("artifacts/B.jsonl")
    for c in CASES:
        if path.exists() and len(path.read_text().splitlines()) >= c["id"]:
            continue
        save(path, run_b(c))
