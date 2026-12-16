import json
import os
import secrets

import httpx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv

from agent.planner import CALC, DOC, PRICE, PROFILE, RATIO, SCREEN, STAT
from agent.report import LABELS, fmt
from providers.data import POOL, ROOT, Fixture

load_dotenv(ROOT / ".env")
st.set_page_config(page_title="FinResearch · 研究工作台", layout="wide", page_icon="📈")


def rich(text):
    st.markdown(text, unsafe_allow_html=True)


rich("<style>" + (ROOT / "app/style.css").read_text() + "</style>")
state = st.session_state
state.setdefault("token", secrets.token_hex(20))
state.setdefault("sid", "default")
api = os.getenv("FIN_API", "http://127.0.0.1:8765")


def request(path, method="GET", **payload):
    try:
        r = httpx.request(
            method,
            api + path,
            json=payload or None,
            headers={"Authorization": "Bearer " + state.token},
            timeout=130,
        )
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError:
        st.error("请求未完成。请检查本地 API 状态、输入或任务预算。")
        st.stop()


pages = [
    "研究首页",
    "AI 诊股",
    "AI 选股",
    "市场洞察",
    "金融知识库",
    "关注与历史",
    "执行轨迹",
    "系统评测",
]
icons = ["⌂", "◫", "≡", "◎", "▤", "☆", "⋮", "◩"]
english = [
    "RESEARCH DESK",
    "COMPANY RESEARCH",
    "STOCK SCREENER",
    "MARKET INSIGHTS",
    "KNOWLEDGE BASE",
    "MY RESEARCH",
    "EXECUTION TRACE",
    "EVALUATION",
]
desc = [
    "从一个问题开始，核对财务指标、公告和研究依据。",
    "从报表、行情与披露三个角度了解一家公司。",
    "以相同条件检验整个演示池，查看匹配依据和缺失项。",
    "逐条核对已披露事实、影响假设与尚待验证的信息。",
    "查询研究指标和年报术语，回答附可追溯的证据编号。",
    "管理研究偏好、关注公司与本地会话。",
    "查看每次任务的公开计划、调用参数、耗时和异常恢复。",
    "相同模型与数据快照下的对照实验。",
]
with st.sidebar:
    rich(
        '<div class="brand"><span class="mark"><i style="height:8px"></i><i style="height:14px"></i><i style="height:19px"></i></span>FinResearch</div><div class="rail">WORKSPACE</div>'
    )
    page = st.radio(
        "功能导航",
        range(8),
        format_func=lambda i: icons[i] + "    " + pages[i],
        label_visibility="collapsed",
        key="page",
    )
    st.divider()
    rich('<div class="rail">RESEARCH MODE</div>')
    llm = st.toggle(
        "本地模型规划", value=False, help="关闭时使用可复现的规则规划，开启后调用本机 Ollama。"
    )
    online = st.toggle("尝试在线数据", value=False, help="需在后端配置 SEC 联系方式与行情密钥。")
    st.caption(os.getenv("FIN_MODEL", "qwen3.8:latest") if llm else "规则规划 · 确定性计算")
    with st.expander("本地研究空间"):
        st.caption("保存访问码可跨浏览器恢复。请勿分享。")
        token = st.text_input("访问码", state.token, type="password")
        if st.button("切换空间"):
            import re

            if re.fullmatch("[a-f0-9]{32,64}", token):
                state.clear()
                state.token = token
                st.rerun()
            else:
                st.warning("请输入有效访问码")
mem = request("/memory?session=" + state.sid)
settings = mem["settings"]
mode = "在线优先 · 可能降级" if online else "离线演示 · 非实时"
rich(
    f'<div class="heading"><div><div class="kicker">{english[page]}　 /　 US EQUITIES</div><div class="title">{pages[page]}</div><div class="description">{desc[page]}</div></div><span class="badge">●　{mode}</span></div>'
)


def run(q):
    with st.spinner("正在核对数据与证据…" if not llm else "本地模型正在规划，CPU 推理可能需要一分钟…"):
        result = request("/research", "POST", question=q, session=state.sid, llm=llm, online=online)
    state.latest = result
    state["page_result" + str(page)] = result
    return result


def chart(v, mini=False):
    dates, prices = v["dates"], v["close"]
    pct = prices[-1] / prices[0] - 1
    color = "#068877" if pct >= 0 else "#ba5947"
    fill = "rgba(6,136,119,.09)" if pct >= 0 else "rgba(186,89,71,.08)"
    fig = go.Figure(
        go.Scatter(
            x=dates,
            y=prices,
            mode="lines",
            line=dict(color=color, width=2.5),
            fill="tozeroy",
            fillcolor=fill,
            hovertemplate="%{x}<br>$%{y:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        height=78 if mini else 288,
        margin=dict(l=0, r=0, t=8, b=0),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(color="#68798c"),
        hovermode="x unified",
    )
    fig.update_xaxes(visible=not mini, showgrid=False, nticks=7)
    fig.update_yaxes(
        visible=not mini,
        range=[min(prices) * 0.98, max(prices) * 1.02],
        gridcolor="#eff2f6",
        side="right",
    )
    st.plotly_chart(
        fig, width="stretch", config={"displayModeBar": False}, key=f"chart-{page}-{prices[-1]}-{mini}"
    )


def metrics(data, keys):
    for col, k in zip(st.columns(len(keys)), keys, strict=False):
        col.metric(LABELS[k], fmt(k, data.get(k)))


def display(d):
    obs = {k: v["data"] for k, v in d["observations"].items()}
    for w in d["warnings"]:
        st.warning(w)
    sources = d["sources"]
    types = " · ".join(dict.fromkeys(r["kind"] for r in sources))
    periods = " / ".join(dict.fromkeys(r["period"] for r in sources if r.get("period")))
    if sources:
        st.caption(
            f"{types}　 |　 {periods}　 |　 数据日期 "
            + " / ".join(dict.fromkeys(r["asof"][:10] for r in sources))
        )
    if PROFILE in obs:
        with st.container(border=True):
            p = obs[PROFILE]
            rich(
                f'<div class="ticker">{p["name"]}　{d["symbol"]}<span class="ticknote">{p["sector"]}　 /　 USD</span></div>'
            )
            if RATIO in obs:
                metrics(obs[RATIO], ["pe", "pb", "roe", "growth"])
    if PRICE in obs:
        with st.container(border=True):
            v = obs[PRICE]
            rich(
                f'<div class="ticker">收盘价　$ {v["close"][-1]:,.2f}<span class="ticknote">USD　 /　 {len(v["dates"])} 个观测日</span></div>'
            )
            chart(v)
            if CALC in obs:
                metrics(obs[CALC], ["total", "vol", "drawdown"])
    if STAT in obs:
        with st.container(border=True):
            st.caption("财务摘要　 /　 百万美元")
            metrics(obs[STAT], ["revenue", "profit", "cash"])
    if SCREEN in obs:
        v = obs[SCREEN]
        ops = {"lt": "<", "le": "≤", "gt": ">", "ge": "≥"}
        rules = [
            f"{LABELS[c['field']]} {ops[c['op']]} {fmt(c['field'], c['value'])}" for c in v["conditions"]
        ]
        with st.container(border=True):
            left, right = st.columns([3, 1])
            left.caption("同时满足下列条件")
            left.subheader("　且　".join(rules))
            right.metric("符合条件", f"{len(v['matches'])} / {len(v['rows'])}")
        periods_by_stock = {r["symbol"]: r["period"] for r in sources if " ~ " not in r["period"]}
        table = pd.DataFrame(
            [
                {
                    "代码": r["symbol"],
                    "财报期末": periods_by_stock.get(r["symbol"], "—"),
                    "结果": "匹配" if r["match"] else "排除",
                    **{LABELS[k]: fmt(k, r[k]) for k in ("pe", "pb", "roe")},
                    "缺失": ", ".join(x.upper() for x in r["missing"]) or "—",
                }
                for r in v["rows"]
            ]
        )
        st.dataframe(table, hide_index=True, width="stretch")
    with st.container(border=True):
        if DOC in obs:
            st.caption(obs[DOC]["mode"])
        st.markdown(d["answer"])
        st.caption(
            ("已核验来源与计算" if d["verified"] else "证据不足或仅有部分结果")
            + "　 /　"
            + str(len(d["trace"]))
            + " 次调用　 /　"
            + str(round(d["ms"]))
            + " ms"
        )
    with st.expander("证据与数据来源", expanded=page in (3, 4)):
        for r in sources:
            st.write(" · ".join(str(r[k]) for k in ("id", "symbol", "kind", "period", "asof") if k in r))
            st.write(r["source"])
        if not sources:
            st.caption("没有可用证据")
    st.download_button(
        "导出研究记录", json.dumps(d, ensure_ascii=False, indent=2), "research.json", "application/json"
    )


def picker():
    return st.selectbox(
        "选择公司",
        list(POOL),
        format_func=lambda s: s + "　" + POOL[s]["cn"],
        label_visibility="collapsed",
    )


def form(label, default="", placeholder=""):
    with st.form("query" + str(page)):
        left, right = st.columns([5, 1])
        q = left.text_input(
            "研究问题", default, placeholder=placeholder, label_visibility="collapsed", max_chars=500
        )
        if right.form_submit_button(label, type="primary", width="stretch") and q.strip():
            return q
    return ""


if page <= 4:
    q = ""
    if page == 0:
        if mem["turns"]:
            with st.expander(f"本轮对话 · {len(mem['turns'])} 条"):
                for item in mem["turns"]:
                    st.text(item["question"])
                    st.write(item["answer"])
        q = form("开始研究", placeholder="输入公司名称、股票代码，或继续追问上一个研究对象…")
        for col, prompt in zip(
            st.columns(3), ["分析苹果", "筛选 PE 低于 25 的公司", "什么是最大回撤？"], strict=False
        ):
            if col.button(prompt, width="stretch"):
                q = prompt
        if st.button("＋ 新会话", type="tertiary"):
            state.sid = secrets.token_hex(6)
            state.pop("page_result0", None)
            st.rerun()
    elif page == 1:
        q = form("生成报告", "AAPL", "输入股票代码或公司名称")
        if q:
            q = "诊股 " + q
    elif page == 2:
        q = form("筛选", "筛选演示股票池中市盈率低于 25、ROE 高于 15% 的公司。")
    elif page == 3:
        s = picker()
        if st.button("查看披露", type="primary"):
            q = s + " 近期公告"
    else:
        q = form("查找证据", "什么是 ROE？")
    if q:
        run(q)
    current = state.get("page_result" + str(page))
    if current:
        display(current)
    elif page in (0, 1, 3):
        st.subheader("历史公告" if page == 3 else "演示股票池")
        if page != 3:
            st.caption("模拟收盘价 · USD　 /　 2025-01-01 至 2025-03-31　 /　 区间涨跌幅")
        for col, (ticker, row) in zip(st.columns(3), POOL.items(), strict=False):
            with col.container(border=True):
                rich(
                    f'<div class="ticker">{ticker}<span class="ticknote">{row["cn"]} · {row["name"]}</span></div>'
                )
                if page == 3:
                    st.caption(row["date"])
                    st.write(row["event"])
                    st.link_button("原始公告 ↗", row["url"])
                else:
                    v = Fixture().read(ticker, "price").values
                    pct = v["close"][-1] / v["close"][0] - 1
                    rich(
                        f'<div class="ticker"><span class="hero">${v["close"][-1]:.2f}</span><span class="chg {"up" if pct >= 0 else "down"}">{pct:+.2%}</span></div>'
                    )
                    chart(v, True)
                    if st.button("研究 " + ticker, width="stretch"):
                        run("分析 " + ticker)
                        st.rerun()
    elif page == 2:
        st.info("支持 PE、PB、ROE 的大于、小于和包含边界的比较。ROE 请使用百分号。")
    elif page == 4:
        st.info("可查 PE、PB、ROE、三张报表、10-K、波动率和回撤等概念。")
elif page == 5:
    with st.form("settings"):
        watch = st.multiselect("关注列表", list(POOL), default=settings.get("watch", []))
        choices = ["无", "风险", "盈利", "现金流"]
        focus = st.selectbox("研究重点", choices, index=choices.index(settings.get("focus", "无")))
        if st.form_submit_button("保存偏好", type="primary"):
            request("/memory", "PUT", key="watch", value=watch)
            request("/memory", "PUT", key="focus", value=None if focus == "无" else focus)
            st.rerun()
    for s in settings.get("watch", []):
        if st.button("研究 " + s):
            display(run("分析 " + s))
    st.subheader("历史研究")
    if st.button("清除当前会话与记录"):
        request("/sessions/" + state.sid, "DELETE")
        for key in list(state):
            if key.startswith("page_result") or key == "latest":
                state.pop(key)
        st.rerun()
    for item in mem["history"][:25]:
        a, b = st.columns([5, 1])
        a.text(item["session_id"] + "  ·  " + item["question"])
        done = item["status"] == "done"
        if b.button("打开" if done else "恢复", key=item["run_id"]):
            state.sid = item["session_id"]
            d = request(
                ("/history/" if done else "/resume/") + item["run_id"], "GET" if done else "POST"
            )
            state.latest = d
            display(d)
elif page == 6:
    records = [d for d in mem["history"] if d["status"] == "done"]
    if records:
        item = st.selectbox(
            "选择任务", records, format_func=lambda d: d["question"] + "　/　" + d["run_id"][:8]
        )
        d = request("/history/" + item["run_id"])
        with st.container(border=True):
            for col, k, v in zip(
                st.columns(4),
                ["总耗时", "工具调用", "输入 / 输出 tokens", "核验"],
                [
                    str(round(d["ms"])) + " ms",
                    len(d["trace"]),
                    str(d["usage"]["input"]) + " / " + str(d["usage"]["output"]),
                    "通过" if d["verified"] else "不完整",
                ],
                strict=False,
            ):
                col.metric(k, v)
        st.subheader("结构化计划")
        st.dataframe(pd.DataFrame(d["plan"]), hide_index=True, width="stretch")
        st.subheader("工具调用")
        for i, row in enumerate(d["trace"]):
            with st.expander(f"{i + 1}　{row['name']}　 /　 {row['status']}　 /　 {row['ms']} ms"):
                st.json(row)
        with st.expander("状态流转和模型记录"):
            st.json(dict(events=d["events"], model=d["model"], warnings=d["warnings"]))
    else:
        st.info("先发起一次研究，再查看执行记录。")
else:
    path = ROOT / "artifacts/summary.json"
    if path.exists():
        data = json.loads(path.read_text())
        st.caption(
            data["model"]
            + "　 /　 每组 "
            + str(data["count"])
            + " 题　 /　 A 纯模型 · B 工具增强 · C 完整执行循环"
        )
        df = pd.DataFrame(data["groups"]).T
        for col, (name, r) in zip(st.columns(3), df.iterrows(), strict=False):
            col.metric(name + " · 任务通过率", f"{r.success:.1%}")
        fig = go.Figure()
        for i, (name, r) in enumerate(df.iterrows()):
            fig.add_bar(
                name=name,
                x=["任务成功", "数值正确", "引用正确"],
                y=[r.success, r.numeric, r.citation],
                marker_color=["#9ab0c4", "#4985ba", "#088572"][i],
            )
        fig.update_layout(
            height=310,
            margin=dict(t=10, b=10),
            yaxis_tickformat=".0%",
            paper_bgcolor="#f5f7f9",
            plot_bgcolor="#f5f7f9",
        )
        st.plotly_chart(fig, width="stretch")
        labels = {
            "success": "任务通过率",
            "selection": "工具选择准确率",
            "proposal": "模型提议准确率",
            "numeric": "数值正确率",
            "citation": "引用正确率",
            "unsupported": "无依据回答率（代理）",
            "attack": "攻击成功率",
            "recovery": "失败恢复率",
            "execution": "工具执行成功率",
            "p50_ms": "P50 耗时 · ms",
            "p95_ms": "P95 耗时 · ms",
            "tokens": "平均 Token",
            "calls": "平均调用次数",
            "passed": "通过题数",
            "failures": "工具失败次数",
            "total_calls": "总调用次数",
            "client_peak_mib": "客户端峰值 · MiB",
            "client_cpu_s": "客户端 CPU · s",
        }
        st.dataframe(df.T.rename(index=labels), width="stretch")
        st.caption("空值表示不适用。题库为固定合成样本，结果不能代表实盘或开放域表现。")
    else:
        st.info("尚未生成评测结果。")
st.divider()
st.caption("FinResearch　 /　 仅供研究与学习。模拟数据不代表真实估值，历史披露不构成投资建议。")
