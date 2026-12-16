"""Evidence-bound text projections. No unvalidated free-form generations."""

import operator

from agent.planner import CALC, DOC, NEWS, PRICE, PROFILE, RATIO, SCREEN, STAT
from guard.policy import INJECTION, trusted
from providers.data import POOL, Router
from providers.metrics import fundamentals, performance
from rag.index import corpus

LABELS = dict(
    pe="PE",
    pb="PB",
    roe="ROE",
    growth="营收增长率",
    revenue="营收",
    cash="经营现金流",
    profit="净利润",
    total="累计收益率",
    vol="年化波动率",
    drawdown="最大回撤",
)


def fmt(k: str, x: float | None) -> str:
    if x is None:
        return "缺失"
    if k in ("roe", "growth", "total", "vol", "drawdown"):
        return f"{x:.2%}"
    return f"{x:,.2f}"


def check(name: str, value: dict, symbol: str, router: Router) -> bool:
    v = value["data"]
    if any(not trusted(r["source"]) or not r["asof"] for r in value["refs"]):
        return False
    if name == DOC:
        docs = {d.id: d for d in corpus()}
        if {(r.get("id"), r["source"]) for r in value["refs"]} != {
            (d["id"], d["source"]) for d in v["hits"]
        }:
            return False
        return all(
            d["id"] in docs
            and d["source"] == docs[d["id"]].source
            and d["text"] == docs[d["id"]].text
            and not INJECTION.search(d["text"])
            for d in v["hits"]
        )
    if not value["refs"]:
        return False
    if name == SCREEN:
        if [r["symbol"] for r in v["rows"]] != list(POOL):
            return False
        provider = Router() if all(r["kind"] == "模拟" for r in value["refs"]) else router
        matches = []
        for row in v["rows"]:
            s = row["symbol"]
            f, p = provider.read(s, "financial"), provider.read(s, "price")
            if not {f.source, p.source} <= {r["source"] for r in value["refs"]}:
                return False
            metrics = fundamentals(
                f.values, p.values["close"][-1] if p.values["dates"][-1] >= f.period else None
            )
            if any(row[k] != x for k, x in metrics.items()):
                return False
            expected = all(
                metrics[c["field"]] is not None
                and getattr(operator, c["op"])(metrics[c["field"]], c["value"])
                for c in v["conditions"]
            )
            if row["match"] != expected:
                return False
            if expected:
                matches.append(s)
        return matches == v["matches"]
    if any(r.get("symbol") != symbol for r in value["refs"]):
        return False
    if name in (RATIO, CALC):
        expected = {router.read(symbol, "price").source}
        if name == RATIO:
            expected.add(router.read(symbol, "financial").source)
        if {r["source"] for r in value["refs"]} != expected:
            return False
    if name == CALC:
        return v == performance(router.read(symbol, "price").values["close"])
    if name == RATIO:
        p = router.read(symbol, "price")
        f = router.read(symbol, "financial")
        close = (
            p.values["close"][-1]
            if (p.kind == "模拟") == (f.kind == "模拟") and p.values["dates"][-1] >= f.period
            else None
        )
        return v == fundamentals(f.values, close)
    key = {PROFILE: "profile", NEWS: "news", STAT: "financial", PRICE: "price"}[name]
    r = router.read(symbol, key)
    return v == r.values and value["refs"][0]["source"] == r.source and not INJECTION.search(str(v))


def render(state: dict) -> str:
    lines = []
    for name, result in state["observations"].items():
        v = result["data"]
        if name == DOC:
            lines.extend(f"{d['text']} [{d['id']}]" for d in v["hits"])
        if name == SCREEN:
            lines.append("符合条件的公司为 " + "、".join(v["matches"]) if v["matches"] else "无匹配")
        if name == NEWS:
            lines.extend(
                [
                    f"披露事实 · {v['event']} [N{state['symbol']}]",
                    f"研究假设 · {v['impact']}",
                    f"待验证 · {v['unknown']}",
                    f"经营风险 · {v['risk']}",
                ]
            )
        if name == PROFILE:
            lines.append(f"{v['name']} · {v['sector']}，关注{v['risk']}。")
        if name == PRICE:
            lines.append(f"期末收盘价 {v['close'][-1]:.2f} USD")
        if name in (RATIO, STAT, CALC):
            lines.append(
                ("财报（百万美元） · " if name == STAT else "")
                + "  /  ".join(f"{LABELS[k]} {fmt(k, v[k])}" for k in v if k in LABELS)
            )
    if not lines:
        return "证据不足，无法确认。"
    if state["intent"] == "report":
        obs = state["observations"]
        v = obs.get(STAT, {}).get("data", {})
        cash, profit = v.get("cash"), v.get("profit")
        if cash is not None and profit is not None:
            lines.append(
                "经营现金流"
                + ("高于" if cash > profit else "不高于")
                + "净利润，需结合营运资金变化判断盈利质量。"
            )
        else:
            lines.append("财务数据缺失，无法比较现金流与净利润。")
    return "\n\n".join(lines)
