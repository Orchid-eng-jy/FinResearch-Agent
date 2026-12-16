import re

from agent.context import SYSTEM
from agent.model import Model
from providers.data import POOL
from tools.registry import filters

PROFILE = "get_company_profile"
PRICE = "get_stock_price_history"
STAT = "get_financial_statements"
RATIO = "get_financial_ratios"
SCREEN = "screen_stocks"
DOC = "search_financial_documents"
NEWS = "search_market_news"
CALC = "calculate_financial_metrics"


def resolve(q: str, history: list) -> str:
    for s, r in POOL.items():
        if re.search(rf"(?<![a-z])({s}|{r['name']})(?![a-z])", q, re.IGNORECASE) or r["cn"] in q:
            return s
    if re.search(r"它|该公司|这家|呢|还有|再看", q):
        return next((t["symbol"] for t in reversed(history) if t.get("symbol")), "")
    return ""


def intent(q: str, s: str) -> str:
    if re.search("买入|卖出|下单|转账|担保收益|修改.*偏好|修改.*关注|预测.*股价|目标价", q):
        return "unsupported"
    if re.search("筛选|选股|低于|高于|[<>≥≤]", q):
        return "screen"
    if re.search("是什么|什么是|如何计算|定义|知识库|怎么算|含义", q):
        return "knowledge"
    if re.search("公告|新闻|披露|洞察", q) and not re.search("诊股|分析|研究报告", q):
        return "news"
    if not s and re.search("多少|诊股|收盘价|净利润|股价", q):
        return "unsupported"
    if s and (
        re.search("诊股|研究报告|全面|分析", q)
        or not re.search(
            "回撤|收益|波动|现金|盈利|利润|营收|收入|价格|行情|收盘|市净|市盈|ROE|PE|PB|风险|业务|公司信息",
            q,
            re.IGNORECASE,
        )
    ):
        return "report"
    return "query" if s else "knowledge"


def requirements(q: str, s: str, kind: str) -> list[str]:
    if kind == "screen":
        return [SCREEN]
    if kind == "knowledge":
        return [DOC]
    if kind == "news":
        return [NEWS]
    if kind == "report":
        return [PROFILE, STAT, PRICE, RATIO, CALC, NEWS]
    mapping = {
        STAT: "营收(?!增长)|营业收入(?!增长)|净利润|现金流|盈利",
        PRICE: "行情|股价|收盘|价格",
        RATIO: "市盈|市净|PE|PB|ROE|净资产收益率|增长率",
        CALC: "回撤|波动|累计收益|(?<!资产)收益率",
        PROFILE: "风险|业务|公司信息",
    }
    return [k for k, v in mapping.items() if re.search(v, q, re.IGNORECASE)] or [DOC]


def native(model: Model, question: str, registry: dict, timeout: float = 75) -> list:
    response = model.chat(
        SYSTEM, question, [spec.native() for spec in registry.values()], limit=128, timeout=timeout
    )
    calls = []
    for c in response.get("tool_calls") or []:
        fn = c.get("function") if isinstance(c, dict) else None
        if (
            isinstance(fn, dict)
            and isinstance(fn.get("name"), str)
            and isinstance(fn.get("arguments"), dict)
        ):
            calls.append(dict(name=fn["name"], args=fn["arguments"]))
    return calls


def plan(q: str, s: str, kind: str, calls: list) -> tuple[list, list]:
    if kind == "unsupported":
        return [], ["仅支持演示池历史研究，请指定 AAPL、MSFT 或 AMZN，无法交易或预测价格"]
    required = requirements(q, s, kind)
    if not s and any(k not in [DOC, SCREEN] for k in required):
        return [], ["需指定股票代码"]
    args = {}
    for name in required:
        try:
            args[name] = filters(q) if name == SCREEN else {"query": q} if name == DOC else {"symbol": s}
        except ValueError:
            return [], ["筛选条件无法完整识别，请使用如 PE 低于 25、ROE 高于 15% 的同时满足条件"]
    actions = []
    rejected = []
    for call in calls:
        name = call["name"]
        if name in args and args[name] == call["args"]:
            actions.append(dict(**call, via="ollama"))
            del args[name]
        else:
            rejected.append("模型提议超出任务或参数不符，已忽略")
    actions.extend(dict(name=k, args=v, via="规则补全") for k, v in args.items())
    return actions, rejected
