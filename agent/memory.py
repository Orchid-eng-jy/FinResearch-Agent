import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from providers.data import POOL, ROOT


class Memory:
    def __init__(self, path: Path = ROOT / ".local/research.sqlite"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS settings(owner TEXT,key TEXT,val TEXT,PRIMARY KEY(owner,key));
            CREATE TABLE IF NOT EXISTS sessions(owner TEXT,sid TEXT,turns TEXT,PRIMARY KEY(owner,sid));
            CREATE TABLE IF NOT EXISTS jobs(owner TEXT,id TEXT,sid TEXT,status TEXT,body TEXT,PRIMARY KEY(owner,id));
            """)

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            yield db

    def settings(self, user: str) -> dict:
        with self.db() as db:
            return {
                k: json.loads(v)
                for k, v in db.execute("SELECT key,val FROM settings WHERE owner=?", (user,))
            }

    def edit(self, user: str, key: str, value: str | list | None) -> None:
        if key not in ("focus", "watch"):
            raise ValueError("未知设置")
        if value is not None:
            if key == "focus" and value not in ("风险", "盈利", "现金流"):
                raise ValueError("未知偏好")
            if key == "watch" and (not isinstance(value, list) or not set(value) <= POOL.keys()):
                raise ValueError("股票池之外")
        with self.db() as db:
            if value is None:
                db.execute("DELETE FROM settings WHERE owner=? AND key=?", (user, key))
            else:
                db.execute(
                    "INSERT OR REPLACE INTO settings VALUES (?,?,?)", (user, key, json.dumps(value))
                )

    def turns(self, user: str, sid: str) -> list:
        with self.db() as db:
            r = db.execute("SELECT turns FROM sessions WHERE owner=? AND sid=?", (user, sid)).fetchone()
            return json.loads(r[0]) if r else []

    def save(self, user: str, sid: str, job: str, status: str, body: dict) -> None:
        with self.db() as db:
            if status == "done":
                row = db.execute(
                    "SELECT turns FROM sessions WHERE owner=? AND sid=?", (user, sid)
                ).fetchone()
                history = json.loads(row[0]) if row else []
                history.append({k: body[k] for k in ("question", "symbol", "answer")})
                db.execute(
                    "INSERT OR REPLACE INTO sessions VALUES(?,?,?)",
                    (user, sid, json.dumps(history[-12:])),
                )
            db.execute(
                "INSERT OR REPLACE INTO jobs VALUES (?,?,?,?,?)",
                (user, job, sid, status, json.dumps(body)),
            )

    def get(self, user: str, job: str) -> dict:
        with self.db() as db:
            r = db.execute("SELECT body FROM jobs WHERE owner=? AND id=?", (user, job)).fetchone()
            if not r:
                raise KeyError(job)
            return json.loads(r[0])

    def history(self, user: str) -> list:
        with self.db() as db:
            return [
                dict(run_id=i, session_id=s, status=k, question=q)
                for i, s, k, q in db.execute(
                    "SELECT id,sid,status,json_extract(body,'$.question') FROM jobs WHERE owner=? ORDER BY rowid DESC LIMIT 100",
                    (user,),
                )
            ]

    def forget(self, user: str, sid: str) -> None:
        with self.db() as db:
            for table in ["sessions", "jobs"]:
                db.execute(f"DELETE FROM {table} WHERE owner=? AND sid=?", (user, sid))
