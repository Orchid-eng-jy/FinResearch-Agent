import json

SYSTEM = "只读研究。仅根据用户任务选择所需工具，可并列调用。禁止交易或改变偏好。概念用文档。"


def clip(s: str, budget: int) -> str:
    # UTF-8 byte count is a conservative upper bound for byte-level BPE.
    return s.encode()[:budget].decode(errors="ignore")


def pack(
    q: str, history: list, focus: str, descriptions: list, results: dict, budget: int = 3000
) -> dict:
    summary = " ".join(dict.fromkeys(t.get("symbol") for t in history[:-2] if t.get("symbol")))
    recent = list(dict.fromkeys(t["question"] for t in history[-2:]))
    fields = {
        "system": SYSTEM,
        "user": q,
        "memory": focus,
        "recent": " | ".join(recent),
        "summary": summary,
        "tools": " ".join(descriptions),
        "evidence": str(list(dict.fromkeys(r["source"] for v in results.values() for r in v["refs"]))),
        "results": json.dumps({k: compact(v["data"]) for k, v in results.items()}, ensure_ascii=False),
    }
    context = {}
    for k, v in fields.items():
        context[k] = clip(v, budget)
        budget -= len(context[k].encode())
    return context


def compact(v: dict) -> dict:
    if "close" in v:
        return {"latest": v["close"][-1], "start": v["close"][0]}
    if "rows" in v:
        return {"matches": v["matches"]}
    if "hits" in v:
        return {d["id"]: d["text"] for d in v["hits"]}
    return v
