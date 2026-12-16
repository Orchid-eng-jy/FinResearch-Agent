from typing import TypedDict


class State(TypedDict, total=False):
    online: bool
    question: str
    session_id: str
    trace_id: str
    run_id: str
    symbol: str
    intent: str
    plan: list
    pending: list
    current: dict
    events: list
    context: dict
    attempts: dict
    steps: int
    observations: dict
    trace: list
    result: dict
    warnings: list
    status: str
    sources: list
    verified: bool
    answer: str
    model: list
    focus: str
    ms: float
    usage: dict
    created: str
    proposals: list
