import operator
import re
from dataclasses import dataclass
from typing import Literal

from langchain_core.tools import StructuredTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import BaseModel, ConfigDict, Field

from providers.data import POOL, Record, Router
from providers.metrics import fundamentals, performance
from rag.index import default_index


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Stock(Args):
    symbol: Literal["AAPL", "MSFT", "AMZN"]


class Query(Args):
    query: str = Field(min_length=1, max_length=500)


class Condition(Args):
    field: Literal["pe", "roe", "pb"]
    op: Literal["gt", "lt", "ge", "le"]
    value: float = Field(ge=-100000, le=100000)


class Filter(Args):
    conditions: list[Condition] = Field(min_length=1, max_length=6)


def filters(q: str) -> dict:
    names = {"市盈率": "pe", "市净率": "pb", "净资产收益率": "roe"}
    ops = {
        "gt": "高于|超过|大于|多于|>",
        "lt": "低于|小于|少于|不到|<",
        "ge": "不低于|大于等于|至少|>=|≥",
        "le": "不高于|不超过|小于等于|至多|<=|≤",
    }
    arr = []
    if re.search(r"或|\bor\b", q, re.IGNORECASE):
        raise ValueError("只支持同时满足的条件")
    q = q.lower().replace("％", "%")
    for word, name in names.items():
        q = q.replace(word, name)
    pat = (
        r"(roe|pe|pb)\s*(?:为|在)?\s*("
        + "|".join(ops[x] for x in ["le", "ge", "lt", "gt"])
        + r")\s*(-?\d+(?:\.\d+)?)\s*(%?)"
    )
    for field, op, n, percent in re.findall(pat, q):
        if percent and field != "roe":
            raise ValueError("倍数不能使用百分比")
        if field == "roe" and not percent and abs(float(n)) > 1:
            raise ValueError("请给 ROE 标注 %")
        arr.append(
            dict(
                field=field,
                op=next(k for k, v in ops.items() if re.fullmatch(v, op)),
                value=float(n) / (100 if percent else 1),
            )
        )
    if len(arr) != len(re.findall(r"roe|pe|pb", q)) or len(arr) != len(
        re.findall(r"-?\d+(?:\.\d+)?", q)
    ):
        raise ValueError("部分条件未识别")
    return Filter(conditions=arr).model_dump()


class Output(BaseModel):
    data: dict
    refs: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


def output(data: dict, *records: Record) -> dict:
    return Output(
        data=data,
        refs=[r.model_dump(exclude={"values", "warning"}) for r in records],
        warnings=[r.warning for r in records if r.warning],
    ).model_dump()


@dataclass
class Spec:
    tool: StructuredTool
    timeout: float = 12
    errors: tuple = (ValueError, TimeoutError, RuntimeError, KeyError, OSError)

    def native(self) -> dict:
        d = convert_to_openai_tool(self.tool)
        d["function"]["parameters"].pop("additionalProperties", None)
        return d


def build(router: Router, index=None) -> dict[str, Spec]:
    registry = {}

    def add(schema, description, timeout=12):
        def deco(fn):
            registry[fn.__name__] = Spec(
                StructuredTool.from_function(fn, args_schema=schema, description=description), timeout
            )
            return fn

        return deco

    def one(s, key):
        r = router.read(s, key)
        return output(r.values, r)

    @add(Stock, "业务概况与风险")
    def get_company_profile(symbol: str) -> dict:
        return one(symbol, "profile")

    @add(Stock, "收盘价序列 USD")
    def get_stock_price_history(symbol: str) -> dict:
        return one(symbol, "price")

    @add(Stock, "营收、净利润、经营现金流，百万美元")
    def get_financial_statements(symbol: str) -> dict:
        return one(symbol, "financial")

    @add(Stock, "PE、PB、ROE、营收增长率", 20)
    def get_financial_ratios(symbol: str) -> dict:
        f, p = router.read(symbol, "financial"), router.read(symbol, "price")
        compatible = (f.kind == "模拟") == (p.kind == "模拟") and p.values["dates"][-1] >= f.period
        out = output(fundamentals(f.values, p.values["close"][-1] if compatible else None), f, p)
        if not compatible:
            out["warnings"].append("价格与财报来源或时间不兼容，不计算 PE、PB")
        return out

    @add(Filter, "全池筛选，ROE 用小数，gt 大于，lt 小于", 55)
    def screen_stocks(conditions: list) -> dict:
        rows = []
        refs = []
        warnings = []
        rules = [Condition.model_validate(c) for c in conditions]
        for s in POOL:
            r = get_financial_ratios(s)
            v = r["data"]
            missing = [k for k, x in v.items() if x is None]
            match = all(
                v[c.field] is not None and getattr(operator, c.op)(v[c.field], c.value) for c in rules
            )
            rows.append(dict(symbol=s, match=match, missing=missing, **v))
            refs.extend(r["refs"])
            warnings.extend(r["warnings"])
        if any(x["kind"] == "模拟" for x in refs) and any(x["kind"] != "模拟" for x in refs):
            res = build(Router())["screen_stocks"].tool.invoke(
                dict(conditions=[c.model_dump() for c in rules])
            )
            res["warnings"].append("不同公司数据来源不一致，全池切换为模拟")
            return res
        return Output(
            data=dict(
                rows=rows,
                conditions=[c.model_dump() for c in rules],
                matches=[x["symbol"] for x in rows if x["match"]],
            ),
            refs=refs,
            warnings=warnings,
        ).model_dump()

    @add(Query, "金融概念、定义、文档证据")
    def search_financial_documents(query: str) -> dict:
        db = index or default_index()
        hits = db.search(query)
        return Output(
            data=dict(hits=hits, mode=db.mode, blocked=db.blocked),
            refs=[{k: d[k] for k in ("id", "source", "asof")} | dict(kind="知识库") for d in hits],
        ).model_dump()

    @add(Stock, "历史公告、影响及风险")
    def search_market_news(symbol: str) -> dict:
        return one(symbol, "news")

    @add(Stock, "累计收益率、年化波动率、最大回撤")
    def calculate_financial_metrics(symbol: str) -> dict:
        p = router.read(symbol, "price")
        return output(performance(p.values["close"]), p)

    return registry
