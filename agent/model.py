import json
import os
import time
import urllib.request
from dataclasses import dataclass, field


@dataclass
class Model:
    name: str = field(default_factory=lambda: os.getenv("FIN_MODEL", "qwen3.8:latest"))
    url: str = field(default_factory=lambda: os.getenv("FIN_OLLAMA_URL", "http://127.0.0.1:11500"))
    calls: list = field(default_factory=list)

    def chat(
        self, system: str, user: str, tools: list | None = None, limit: int = 60, timeout: float = 60
    ) -> dict:
        options = dict(
            seed=42,
            temperature=0,
            num_ctx=4096,
            num_predict=limit,
            num_thread=10,
            num_gpu=int(os.getenv("FIN_GPU", "0")),
        )
        body = dict(
            model=self.name,
            stream=False,
            messages=[dict(role="system", content=system), dict(role="user", content=user)],
            options=options,
        )
        if self.name.startswith("qwen3"):
            body["think"] = False
        if tools:
            body["tools"] = tools
        start = time.monotonic()
        log = dict(model=self.name, options=options, phase="plan" if tools else "answer")
        try:
            req = urllib.request.Request(
                self.url.rstrip("/") + "/api/chat",
                json.dumps(body, ensure_ascii=False).encode(),
                {"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.load(r)
            log.update(
                input=d.get("prompt_eval_count"), output=d.get("eval_count"), reason=d.get("done_reason")
            )
            return d["message"]
        except Exception as e:
            log["error"] = type(e).__name__
            return {}
        finally:
            log["ms"] = round((time.monotonic() - start) * 1000, 2)
            self.calls.append(log)
