from __future__ import annotations

import itertools
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from langgraph.graph import END, START, StateGraph

from agent import planner
from agent.context import pack
from agent.executor import execute
from agent.memory import Memory
from agent.model import Model
from agent.report import check, render
from agent.state import State
from guard.policy import authorize, clean
from providers.data import ROOT, Router
from tools.registry import build

MAX_CALLS = 9
MAX_STEPS = 70


class Harness:
    """Each invocation owns its registry, budget, mutable model and provider cache."""

    def __init__(
        self,
        memory: Memory | None = None,
        log: Path | None = ROOT / ".local/runs.jsonl",
        online: bool = False,
        llm: bool = True,
        timeout: float = 100,
        index=None,
        fail: str = "",
        model: Model | None = None,
    ):
        self.mem = memory or Memory()
        self.log = log
        self.llm = llm
        self.online = online
        self.timeout = timeout
        self.index = index
        self.fail = fail
        self.model = model or Model()
        self.router = Router(online)
        self.registry = build(self.router, index)
        graph = StateGraph(State)
        sequence = [
            "input",
            "intent_recognition",
            "planning",
            "context_assembly",
            "tool_selection",
            "runtime_guard",
            "execution",
            "observation",
            "state_update",
        ]
        for name in sequence + ["verification", "final_response"]:
            graph.add_node(name, self.wrap(name))
        graph.add_edge(START, "input")
        for a, b in itertools.pairwise(sequence):
            if a not in ("context_assembly", "runtime_guard"):
                graph.add_edge(a, b)
        graph.add_conditional_edges(
            "context_assembly", self.next_node, ["tool_selection", "verification"]
        )
        graph.add_conditional_edges(
            "runtime_guard",
            lambda s: "execution" if s["status"] == "allowed" else "verification",
            ["execution", "verification"],
        )
        graph.add_edge("state_update", "context_assembly")
        graph.add_edge("verification", "final_response")
        graph.add_edge("final_response", END)
        self.graph = graph.compile()

    def remaining(self) -> float:
        return self.deadline - time.monotonic()

    def wrap(self, name: str):
        def node(state: State) -> State:
            start = time.monotonic()
            changes = getattr(self, name)(state)
            event = dict(
                node=name,
                ms=round((time.monotonic() - start) * 1000, 3),
                pending=len(changes.get("pending", state.get("pending", []))),
            )
            if name == "context_assembly":
                event["bytes"] = sum(len(v.encode()) for v in changes["context"].values())
            changes.update(steps=state.get("steps", 0) + 1, events=state.get("events", []) + [event])
            return changes

        return node

    def input(self, s: State) -> State:
        self.history = self.mem.turns(self.user, s["session_id"])
        return dict(focus=self.mem.settings(self.user).get("focus", ""))

    def intent_recognition(self, s: State) -> State:
        symbol = planner.resolve(s["question"], self.history)
        return dict(symbol=symbol, intent=planner.intent(s["question"], symbol))

    def planning(self, s: State) -> State:
        if self.resume:
            return dict(
                plan=s["plan"],
                pending=s["pending"],
                intent=self.resume["intent"],
                symbol=self.resume["symbol"],
            )
        calls = []
        warn = []
        if self.llm and self.remaining() > 1 and s["intent"] != "unsupported":
            q = s["question"]
            if s["symbol"] and not planner.resolve(q, []):
                q = "研究对象 " + s["symbol"] + " " + q
            registry = self.registry
            if s["intent"] == "report":
                registry = {k: self.registry[k] for k in [planner.PROFILE, planner.STAT, planner.PRICE]}
                q += "。只调用一个工具作为分析起点。"
            calls = planner.native(self.model, q, registry, min(75, self.remaining() * 0.8))
            if not calls:
                warn.append("模型未返回工具调用，使用本地规则规划")
        actions, rejected = planner.plan(s["question"], s["symbol"], s["intent"], calls)
        return dict(
            proposals=[x["name"] for x in calls if x["name"] in self.registry],
            plan=actions,
            pending=actions,
            warnings=warn + rejected,
        )

    def context_assembly(self, s: State) -> State:
        return dict(
            context=pack(
                s["question"],
                self.history,
                s["focus"],
                [i.tool.description for i in self.registry.values()],
                s["observations"],
            )
        )

    def next_node(self, s: State) -> str:
        return "tool_selection" if s["pending"] else "verification"

    def tool_selection(self, s: State) -> State:
        return dict(current=s["pending"][0])

    def runtime_guard(self, s: State) -> State:
        a = s["current"]
        try:
            if len(s["trace"]) >= MAX_CALLS or self.remaining() <= 0 or s["steps"] >= MAX_STEPS:
                raise TimeoutError()
            args = authorize(a["name"], a["args"], {r["name"] for r in s["plan"]}, self.registry)
            return dict(status="allowed", current=dict(a, args=args))
        except (PermissionError, ValueError, TimeoutError) as exc:
            return dict(
                status="denied", warnings=s["warnings"] + ["工具受限或预算耗尽 " + type(exc).__name__]
            )

    def execution(self, s: State) -> State:
        a = s["current"]
        name = a["name"]
        n = s["attempts"].get(name, 0)
        result, row = execute(
            self.registry[name], a, max(0.001, self.remaining()), name == self.fail and n == 0
        )
        row["attempt"] = n + 1
        return dict(result=result, trace=s["trace"] + [row], attempts={**s["attempts"], name: n + 1})

    def observation(self, s: State) -> State:
        a = s["current"]
        row = s["trace"][-1]
        pending = s["pending"][1:]
        warnings = s["warnings"][:]
        if row["status"] == "error":
            if row["retryable"] and row["attempt"] < 2:
                pending = [dict(a, via="重试")] + pending
            else:
                warnings.append(a["name"] + " 不可用，保留部分结果")
        elif (
            a["name"] == planner.NEWS
            and s["result"].get("warnings")
            and not any(x["name"] == planner.DOC for x in s["plan"])
        ):
            # Change the plan when the filings service fails. Use the local release as cross-reference.
            extra = dict(name=planner.DOC, args=dict(query=s["symbol"] + " 公告"), via="披露降级后查证")
            return dict(pending=pending + [extra], plan=s["plan"] + [extra])
        return dict(pending=pending, warnings=warnings)

    def state_update(self, s: State) -> State:
        obs = s["observations"].copy()
        warn = s["warnings"][:]
        if s["result"]:
            obs[s["current"]["name"]] = s["result"]
            warn.extend(s["result"]["warnings"])
        change = dict(observations=obs, warnings=list(dict.fromkeys(warn)), result={})
        self.mem.save(self.user, s["session_id"], s["run_id"], "checkpoint", {**s, **change})
        return change

    def verification(self, s: State) -> State:
        accepted = {}
        refs = {}
        warn = s["warnings"][:]
        for name, v in s["observations"].items():
            expected = next(a["args"] for a in s["plan"] if a["name"] == name)
            try:
                valid = check(name, v, s["symbol"], self.router) and (
                    name != planner.SCREEN or v["data"]["conditions"] == expected["conditions"]
                )
            except (TypeError, KeyError, ValueError, IndexError, AttributeError):
                valid = False
            if valid:
                accepted[name] = v
                for r in v["refs"]:
                    refs[r["source"], r.get("id")] = r
            else:
                warn.append("来源或数值校验失败 " + name)
        valid = bool(refs) and not s["pending"] and all(x["name"] in accepted for x in s["plan"])
        return dict(observations=accepted, sources=list(refs.values()), verified=valid, warnings=warn)

    def final_response(self, s: State) -> State:
        answer = render(s)
        if self.llm and s["intent"] == "report" and s["verified"] and self.remaining() > 2:
            choices = {
                "风险": "结合公告核对经营风险及其持续时间。",
                "盈利": "对照上年同期，检查利润增长能否持续。",
                "现金流": "比较经营现金流与净利润，检查应收账款变化。",
            }
            result = self.model.chat(
                "根据研究数据为初学者选择最相关的后续研究主题。只输出风险、盈利或现金流。",
                s["focus"] + " " + s["question"] + " " + s["context"]["results"][:280],
                limit=12,
                timeout=min(30, self.remaining()),
            )
            choice = result.get("content", "").strip()
            if choice in choices:
                answer += "\n\n模型建议核查 · " + choices[choice]
        if s["focus"] and s["intent"] == "report" and s["verified"]:
            note = {
                "风险": "核对风险因素与近期披露是否一致。",
                "现金流": "关注经营现金流与利润的差异。",
                "盈利": "核对净利润与股东权益的变化。",
            }
            answer += "\n\n研究偏好 · " + note[s["focus"]]
        return dict(answer=answer, status="done")

    def run(self, q: str, user: str = "demo", sid: str = "default", resume: str | None = None) -> dict:
        start = time.monotonic()
        self.deadline = start + self.timeout
        self.user = user
        self.model.calls.clear()
        self.router.cache.clear()
        self.resume = self.mem.get(user, resume) if resume else None
        initial = State(
            online=self.online,
            question=clean(q.strip())[:500],
            trace_id=uuid.uuid4().hex,
            run_id=uuid.uuid4().hex,
            session_id=sid,
            observations={},
            trace=[],
            warnings=[],
            attempts={},
            events=[],
            created=datetime.now(timezone.utc).isoformat(),
        )
        if self.resume:
            if self.resume["status"] == "done":
                raise ValueError("任务已完成")
            if self.resume.get("online"):
                # Rebuild online observations as a unit instead of mixing old and new data.
                self.router.online = True
                self.resume.update(
                    pending=self.resume["plan"],
                    trace=[],
                    attempts={},
                    observations={},
                    events=[],
                    steps=0,
                )
            initial.update(self.resume)
        out = self.graph.invoke(initial, {"recursion_limit": MAX_STEPS + 12})
        out["ms"] = round((time.monotonic() - start) * 1000, 2)
        out["model"] = list(self.model.calls)
        out["usage"] = {
            k: sum(c[k] for c in out["model"])
            if all(c.get(k) is not None for c in out["model"])
            else None
            for k in ("input", "output")
        }
        self.mem.save(user, out["session_id"], out["run_id"], "done", out)
        if self.log:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            with self.log.open("a") as f:
                f.write(
                    json.dumps(
                        {k: v for k, v in out.items() if k not in ("context", "observations")},
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        return out
