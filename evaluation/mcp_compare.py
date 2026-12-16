import asyncio
import json
import os
import statistics
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agent.planner import RATIO
from tools.registry import Router, build


async def compare():
    reg = build(Router())
    env = {
        k: os.environ[k]
        for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "TOKENIZERS_PARALLELISM")
        if k in os.environ
    }
    param = StdioServerParameters(command=sys.executable, args=["-m", "tools.mcp_server"], env=env)
    start = time.monotonic()
    async with stdio_client(param) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        assert {t.name for t in (await session.list_tools()).tools} == set(reg)
        cold = (time.monotonic() - start) * 1000
        timings = {"native": [], "stdio": []}
        for i in range(11):
            args = dict(symbol="MSFT")
            t = time.monotonic()
            expected = reg[RATIO].tool.invoke(args)
            m = time.monotonic()
            r = await session.call_tool(RATIO, args)
            end = time.monotonic()
            assert not r.isError and json.loads(r.content[0].text) == expected
            if i:
                timings["native"].append((m - t) * 1000)
                timings["stdio"].append((end - m) * 1000)
        out = dict(
            init_ms=cold,
            tool=RATIO,
            raw_ms=timings,
            median_ms={k: statistics.median(v) for k, v in timings.items()},
        )
        Path("artifacts/mcp.json").write_text(json.dumps(out, indent=2))
        print(out["median_ms"])


if __name__ == "__main__":
    asyncio.run(compare())
