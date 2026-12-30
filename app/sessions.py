"""Session store (SQLite): accumulated requirements, history and the last solution."""
import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone

from . import config

MAX_TURNS = 40


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    db = config.session_db()
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db, timeout=10)
    conn.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
    return conn


def new() -> dict:
    return {"session_id": str(uuid.uuid4()), "created_at": now(), "requirements": {},
            "history": [], "last_solution": None, "approvals": []}


def get(session_id: str) -> dict | None:
    with closing(_connect()) as conn:
        row = conn.execute("SELECT data FROM sessions WHERE id = ?", (session_id,)).fetchone()
    return json.loads(row[0]) if row else None


def save(session: dict) -> None:
    session["history"] = session["history"][-MAX_TURNS:]
    with closing(_connect()) as conn, conn:
        conn.execute("INSERT OR REPLACE INTO sessions (id, data) VALUES (?, ?)",
                     (session["session_id"], json.dumps(session)))


def delete(session_id: str) -> bool:
    with closing(_connect()) as conn, conn:
        return conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,)).rowcount > 0
