"""Local live integration smoke test with disposable workspace."""

import json
import secrets
from pathlib import Path

import httpx

client = httpx.Client(
    base_url="http://127.0.0.1:8765",
    headers={"Authorization": "Bearer " + secrets.token_hex(20)},
    timeout=130,
)
for i, q in enumerate(
    [
        "分析苹果",
        "它的最大回撤呢？",
        "筛选演示股票池中市盈率低于 25、ROE 高于 15% 的公司。",
        "ROE 是什么？",
        "微软最新公告",
    ]
):
    r = client.post("/research", json={"question": q, "llm": i == 0}).raise_for_status().json()
    print(r["question"], r["verified"], r["ms"], r["model"], r["warnings"], flush=True)
    assert r["verified"]
    if i == 0:
        assert len(r["observations"]) == 6
        Path("artifacts/trace.json").write_text(json.dumps(r, ensure_ascii=False, indent=2))
    if i == 1:
        assert r["symbol"] == "AAPL"
    if i == 2:
        assert r["observations"]["screen_stocks"]["data"]["matches"] == ["AAPL"]
client.delete("/sessions/default").raise_for_status()
