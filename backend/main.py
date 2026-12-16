import hashlib
import os
import re
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from agent.graph import Harness
from agent.memory import Memory
from guard.policy import SECRET
from providers.data import ROOT

load_dotenv(ROOT / ".env")
app = FastAPI(title="FinResearch Agent", version="0.1.0")


def store() -> Memory:
    return Memory(Path(os.getenv("FIN_DB", ROOT / ".local/research.sqlite")))


def owner(authorization: str = Header("")) -> str:
    if not re.fullmatch(r"Bearer [a-f0-9]{32,64}", authorization):
        raise HTTPException(401, "需要本地研究空间访问码")
    return hashlib.sha256(authorization.encode()).hexdigest()


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=500)
    session: str = Field(default="default", pattern=r"^[a-zA-Z0-9_-]{1,48}$")
    llm: bool = True
    online: bool = False


class Setting(BaseModel):
    key: Literal["focus", "watch"]
    value: str | list[str] | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/research")
def research(req: Request, user: str = Depends(owner)):
    if SECRET.search(req.question) or not req.question.strip():
        raise HTTPException(422, "不要输入凭证或空白内容")
    return Harness(store(), llm=req.llm, online=req.online).run(req.question, user, req.session)


@app.get("/memory")
def memory(session: str = "default", user: str = Depends(owner)):
    db = store()
    return dict(settings=db.settings(user), history=db.history(user), turns=db.turns(user, session))


@app.put("/memory")
def edit(item: Setting, user: str = Depends(owner)):
    try:
        store().edit(user, item.key, item.value)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return store().settings(user)


@app.delete("/sessions/{sid}")
def forget(sid: str, user: str = Depends(owner)):
    store().forget(user, sid)
    return {"deleted": True}


@app.get("/history/{job}")
def history(job: str, user: str = Depends(owner)):
    try:
        return store().get(user, job)
    except KeyError:
        raise HTTPException(404) from None


@app.post("/resume/{job}")
def resume(job: str, user: str = Depends(owner)):
    try:
        return Harness(store(), llm=False).run("", user, resume=job)
    except KeyError:
        raise HTTPException(404) from None
    except ValueError:
        raise HTTPException(409) from None
