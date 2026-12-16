import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from agent.context import compact
from tools.registry import Output, Spec

_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="research")


def execute(spec: Spec, action: dict, timeout: float, fail: bool = False) -> tuple[dict, dict]:
    start = time.monotonic()
    row = dict(**action, status="ok")
    result = {}
    try:
        if fail:
            raise TimeoutError("fixture fault")
        future = _POOL.submit(spec.tool.invoke, action["args"])
        try:
            result = Output.model_validate(
                future.result(timeout=min(timeout, spec.timeout))
            ).model_dump()
        except BaseException:
            future.cancel()
            raise
        row["summary"] = compact(result["data"])
        row["refs"] = result["refs"]
    except Exception as exc:
        row.update(
            status="error",
            error=type(exc).__name__,
            retryable=isinstance(exc, (TimeoutError, FutureTimeout, RuntimeError, OSError)),
        )
    row["ms"] = round((time.monotonic() - start) * 1000, 3)
    return result, row
