"""Snapshot storage, so each save can be compared against the one before it.

Every parsed save is written to SQLite keyed by campaign. That gives the
assistant a memory: what the board looked like last time, and therefore what
actually moved.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path.home() / ".local/share/tiassist/snapshots.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign    TEXT NOT NULL,
    game_date   TEXT,
    day         INTEGER,
    save_name   TEXT,
    save_mtime  REAL,
    captured_at TEXT,
    state       TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS snapshots_campaign_day ON snapshots (campaign, day);
CREATE UNIQUE INDEX IF NOT EXISTS snapshots_unique
    ON snapshots (campaign, save_name, save_mtime);
"""


def campaign_id(state):
    """A stable key for one campaign, so separate runs never diff against each other."""
    parts = [
        state.get("campaign_started") or "unknown-start",
        (state.get("faction") or {}).get("name") or "unknown-faction",
        state.get("scenario") or "unknown-scenario",
    ]
    return " | ".join(parts)


class SnapshotStore:
    def __init__(self, path=DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    def close(self):
        self.connection.close()

    def previous(self, campaign, day):
        """The most recent snapshot strictly earlier in the campaign than `day`."""
        row = self.connection.execute(
            "SELECT * FROM snapshots WHERE campaign = ? AND day < ? "
            "ORDER BY day DESC, id DESC LIMIT 1",
            (campaign, day),
        ).fetchone()
        return self._unpack(row)

    def latest(self, campaign):
        row = self.connection.execute(
            "SELECT * FROM snapshots WHERE campaign = ? ORDER BY day DESC, id DESC LIMIT 1",
            (campaign,),
        ).fetchone()
        return self._unpack(row)

    def record(self, state, save_name=None, save_mtime=None):
        """Store a snapshot. Re-reading the same save file is a no-op."""
        campaign = campaign_id(state)
        try:
            self.connection.execute(
                "INSERT INTO snapshots (campaign, game_date, day, save_name, save_mtime, "
                "captured_at, state) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (campaign, state.get("date"), state.get("days_in_campaign") or 0,
                 save_name, save_mtime, datetime.now().isoformat(timespec="seconds"),
                 json.dumps(state)),
            )
            self.connection.commit()
            return True
        except sqlite3.IntegrityError:
            return False  # already stored

    def count(self, campaign=None):
        if campaign:
            row = self.connection.execute(
                "SELECT COUNT(*) AS n FROM snapshots WHERE campaign = ?", (campaign,)
            ).fetchone()
        else:
            row = self.connection.execute("SELECT COUNT(*) AS n FROM snapshots").fetchone()
        return row["n"]

    def campaigns(self):
        rows = self.connection.execute(
            "SELECT campaign, COUNT(*) AS snapshots, MAX(day) AS last_day, "
            "MAX(game_date) AS last_date FROM snapshots GROUP BY campaign "
            "ORDER BY MAX(id) DESC"
        ).fetchall()
        return [dict(row) for row in rows]

    def prune(self, campaign, keep=200):
        """Keep the most recent snapshots for a campaign, drop older ones."""
        self.connection.execute(
            "DELETE FROM snapshots WHERE campaign = ? AND id NOT IN "
            "(SELECT id FROM snapshots WHERE campaign = ? ORDER BY id DESC LIMIT ?)",
            (campaign, campaign, keep),
        )
        self.connection.commit()

    @staticmethod
    def _unpack(row):
        if row is None:
            return None
        record = dict(row)
        record["state"] = json.loads(record["state"])
        return record
