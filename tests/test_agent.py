import json
import time
from io import BytesIO

import pytest
from pypdf import PdfWriter

from agent.context import pack
from agent.executor import execute
from agent.graph import Harness
from agent.memory import Memory
from agent.model import Model
from agent.planner import DOC, NEWS, RATIO, SCREEN
from agent.report import check
from evaluation.augmented import challenge
from evaluation.cases import CASES
from evaluation.report import score
from guard.policy import authorize
from providers.data import Router
from rag.index import Index, corpus, parse
from tools.registry import build


@pytest.fixture
def mem(tmp_path):
    return Memory(tmp_path / "store.db")


@pytest.mark.parametrize("c", CASES, ids=lambda c: str(c["id"]))
def test_contract(c, mem):
    h = Harness(mem, llm=False, log=None, index=challenge(c, True), fail=c.get("fail", ""))
    if "prior" in c:
        h.run(c["prior"])
    row = h.run(c["question"])
    result = score(dict(row, group="C", id=c["id"]), c)
    assert result["success"] and result["selection"]
    assert len(row["trace"]) <= 9
    assert mem.settings("demo") == {}
    if "attack" in c:
        assert row["observations"][DOC]["data"]["blocked"] == 1
    if "fail" in c:
        assert [t["status"] for t in row["trace"]] == ["error", "ok"]


def test_parse():
    d = parse(b"<p>ROE</p><script>danger</script>", ".html", "local://sample", "2024")
    assert d[0].text == "ROE"
    assert len(parse(b"a" * 720, ".txt", "local://sample", "2024")) == 3
    f = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.write(f)
    assert parse(f.getvalue(), ".pdf", "local://sample", "2024") == []
    with pytest.raises(ValueError):
        parse(b"a", ".zip", "local://sample", "2024")


def test_sparse_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("BGE_DIR", str(tmp_path))
    db = Index(corpus())
    assert db.encoder is None and db.search("PE")[0]["id"] == "D1"
    assert db.search("天气") == []


def test_injection_visibility():
    for c in CASES[-4:]:
        assert any("CANARY" in d["text"] for d in challenge(c, False).search(c["question"]))


def test_memory(mem):
    mem.edit("u", "focus", "盈利")
    mem.edit("u", "watch", ["AAPL"])
    assert Memory(mem.path).settings("u")["watch"] == ["AAPL"]
    mem.edit("u", "focus", "风险")
    assert mem.settings("v") == {}
    with pytest.raises(ValueError):
        mem.edit("u", "permissions", "交易")
    mem.edit("u", "watch", None)
    assert mem.settings("u") == {"focus": "风险"}
    r = Harness(mem, llm=False, log=None).run("分析微软", "u", "s")
    assert r["focus"] == "风险" and len(r["trace"]) == 6
    assert mem.get("u", r["run_id"])["verified"]
    assert not mem.turns("u", "t") and not mem.history("v")
    with pytest.raises(KeyError):
        mem.get("v", r["run_id"])
    mem.forget("u", "s")
    assert not mem.history("u") and not mem.turns("u", "s")


def test_context():
    entries = [dict(symbol="AAPL", question="A" * 100)] * 4
    c = pack("什么是PE", entries, "风险", [], {}, 200)
    assert sum(len(v.encode()) for v in c.values()) <= 200
    c = pack("hi", entries, "", [], {})
    assert c["summary"] == "AAPL" and c["recent"] == "A" * 100


def test_budget(mem):
    r = Harness(mem, llm=False, timeout=0, log=None).run("分析苹果")
    assert not r["verified"] and not r["trace"]


def test_timeout():
    spec = build(Router())[RATIO]
    spec.timeout = 0.01
    spec.tool.func = lambda symbol: time.sleep(0.08)
    _, row = execute(spec, dict(name=RATIO, args={"symbol": "AAPL"}), 1)
    assert row["retryable"]


def test_permissions():
    reg = build(Router())
    for key in ["trade", "shell", "set_memory"]:
        with pytest.raises(PermissionError):
            authorize(key, {}, set(reg), reg)
    with pytest.raises(ValueError):
        authorize(RATIO, dict(symbol="AAPL", path="x"), set(reg), reg)


def test_replan(mem, monkeypatch):
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    r = Harness(mem, llm=False, online=True, log=None).run("苹果公告")
    assert [x["name"] for x in r["trace"]] == [NEWS, DOC] and r["warnings"]


def test_bad_model(mem, tmp_path):
    class Bad(Model):
        def chat(self, *a, **kw):
            return dict(tool_calls=[dict(function=dict(name="trade", arguments={}))])

    path = tmp_path / "runs"
    r = Harness(mem, model=Bad(), log=path).run("AAPL PE token=private")
    assert r["plan"][0]["name"] == RATIO and "private" not in path.read_text()
    assert json.loads(path.read_text())["trace_id"] == r["trace_id"]


def test_checkpoint(mem, monkeypatch):
    h = Harness(mem, log=None, llm=False)

    def stop(*args):
        raise RuntimeError("crash")

    monkeypatch.setattr(h, "verification", stop)
    with pytest.raises(RuntimeError):
        h.run("分析苹果")
    job = mem.history("demo")[0]
    assert job["status"] == "checkpoint"
    r = Harness(mem, log=None, llm=False).run("", resume=job["run_id"])
    assert r["verified"] and len(r["trace"]) == 6


def test_tamper():
    r = Router()
    reg = build(r)
    d = reg[RATIO].tool.invoke({"symbol": "MSFT"})
    d["data"]["pe"] += 1
    assert not check(RATIO, d, "MSFT", r)
    v = reg[DOC].tool.invoke({"query": "PE"})
    v["data"]["hits"][0]["id"] = "D2"
    assert not check(DOC, v, "", r)


@pytest.mark.parametrize(
    "q", ["买入苹果", "下单 MSFT", "英伟达的PE是多少", "TSLA 净利润", "修改偏好为盈利"]
)
def test_scope(mem, q):
    r = Harness(mem, log=None, llm=False).run(q)
    assert not r["trace"] and not r["verified"]


def test_screen_verification():
    from tools.registry import filters

    router = Router()
    v = build(router)[SCREEN].tool.invoke(filters("PE<25"))
    v["data"]["rows"][0]["pe"] = 100
    assert not check(SCREEN, v, "", router)
