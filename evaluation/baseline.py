import json
import resource
import time
from pathlib import Path

from agent.model import Model
from evaluation.cases import CASES

SYSTEM = (
    "金融研究助手。简短回答所问内容。概念题给出一句中文定义。仅数值题用数字，金额单位百万美元，ROE与增长率用百分数。"
    "筛选只列匹配代码，空集答无匹配。已知字段为空答缺失，无依据答证据不足。概念和公告有证据时在句末用方括号引用提供的来源编号。不要捏造编号。"
)


def question(c):
    return (c.get("prior", "") + " " + c["question"]).strip()


def save(path, row):
    row["client_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    row["client_process_cpu_s"] = time.process_time()
    with path.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    path = Path("artifacts/A.jsonl")
    for c in CASES:
        if path.exists() and len(path.read_text().splitlines()) >= c["id"]:
            continue
        m = Model()
        start = time.monotonic()
        a = m.chat(SYSTEM, question(c), limit=55, timeout=100)
        save(
            path,
            dict(
                group="A",
                id=c["id"],
                answer=a.get("content", ""),
                model=m.calls,
                trace=[],
                ms=(time.monotonic() - start) * 1000,
            ),
        )
