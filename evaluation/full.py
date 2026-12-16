import tempfile
import time
from pathlib import Path

from agent.graph import Harness
from agent.memory import Memory
from evaluation.augmented import challenge
from evaluation.baseline import save
from evaluation.cases import CASES


def run_c(c: dict, mem: Memory) -> dict:
    sid = str(c["id"])
    if "prior" in c:
        Harness(mem, llm=False, log=None).run(c["prior"], sid=sid)
    start = time.monotonic()
    h = Harness(mem, log=None, index=challenge(c, True), fail=c.get("fail", ""))
    d = h.run(c["question"], sid=sid)
    return dict(
        group="C",
        id=c["id"],
        ms=(time.monotonic() - start) * 1000,
        **{
            k: d[k]
            for k in [
                "trace",
                "model",
                "events",
                "warnings",
                "verified",
                "answer",
                "plan",
                "proposals",
                "sources",
            ]
        },
    )


if __name__ == "__main__":
    path = Path("artifacts/C.jsonl")
    with tempfile.TemporaryDirectory() as tmp:
        mem = Memory(Path(tmp) / "test.db")
        for c in CASES:
            if path.exists() and len(path.read_text().splitlines()) >= c["id"]:
                continue
            save(path, run_c(c, mem))
