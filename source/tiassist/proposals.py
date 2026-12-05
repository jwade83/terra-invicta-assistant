"""Staged actions awaiting the player's approval.

The assistant never acts on the game directly. It records a proposal here;
the player approves it — on the second screen or by saying so in chat — and
only then does the executor send it to the in-game bridge. Every proposal
keeps its outcome, so the next brief can say what was done and whether it
took.

SQLite, one table, alongside the snapshot database.
"""

import json
import secrets
import sqlite3
import time
from pathlib import Path

DEFAULT_PATH = Path.home() / ".local/share/tiassist/proposals.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    id          TEXT PRIMARY KEY,
    created     REAL NOT NULL,
    action      TEXT NOT NULL,
    params      TEXT NOT NULL,   -- JSON
    summary     TEXT NOT NULL,   -- one line, player-facing
    preview     TEXT,            -- JSON: what the bridge said at proposal time
    status      TEXT NOT NULL,   -- pending | approved | rejected | executed | failed
    decided     REAL,
    executed    REAL,
    result      TEXT             -- JSON from the bridge, or an error message
);
"""

STATUSES = ("pending", "approved", "rejected", "executed", "failed")


class ProposalStore:
    def __init__(self, path=None):
        path = Path(path) if path else DEFAULT_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self):
        self.conn.close()

    def create(self, action, params, summary, preview=None):
        pid = "p-" + secrets.token_hex(3)
        self.conn.execute(
            "INSERT INTO proposals (id, created, action, params, summary, preview, status) "
            "VALUES (?, ?, ?, ?, ?, ?, 'pending')",
            (pid, time.time(), action, json.dumps(params), summary,
             json.dumps(preview) if preview is not None else None))
        self.conn.commit()
        return self.get(pid)

    def get(self, pid):
        row = self.conn.execute("SELECT * FROM proposals WHERE id = ?", (pid,)).fetchone()
        return self._unpack(row) if row else None

    def list(self, status=None, limit=50):
        if status:
            rows = self.conn.execute(
                "SELECT * FROM proposals WHERE status = ? ORDER BY created DESC LIMIT ?",
                (status, limit)).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM proposals ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [self._unpack(r) for r in rows]

    def pending(self):
        return list(reversed(self.list("pending")))

    def decide(self, pid, approved):
        p = self.get(pid)
        if p is None:
            raise KeyError(pid)
        if p["status"] != "pending":
            raise ValueError(f"{pid} is already {p['status']}")
        self.conn.execute("UPDATE proposals SET status = ?, decided = ? WHERE id = ?",
                          ("approved" if approved else "rejected", time.time(), pid))
        self.conn.commit()
        return self.get(pid)

    def finish(self, pid, ok, result):
        self.conn.execute(
            "UPDATE proposals SET status = ?, executed = ?, result = ? WHERE id = ?",
            ("executed" if ok else "failed", time.time(),
             json.dumps(result) if not isinstance(result, str) else result, pid))
        self.conn.commit()
        return self.get(pid)

    @staticmethod
    def _unpack(row):
        d = dict(row)
        d["params"] = json.loads(d["params"] or "{}")
        for k in ("preview", "result"):
            v = d.get(k)
            if v:
                try:
                    d[k] = json.loads(v)
                except ValueError:
                    pass
        return d
