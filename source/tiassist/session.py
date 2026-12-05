"""Shared state between the save watcher and the web view."""

import threading
import time
import traceback
from datetime import datetime

from . import diff as diff_mod
from . import digest as digest_mod
from . import parse, saves
from .history import SnapshotStore, campaign_id
from .llm import Assistant
from .names import Names
from .notify import Notifier


class Session:
    def __init__(self, cfg):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.names = Names(cfg.localization_dir)
        self.assistant = Assistant(cfg)
        self.store = SnapshotStore(cfg.db_path) if cfg.db_path else SnapshotStore()
        self.notifier = Notifier(cfg)
        self.campaign = None
        self.changes = None
        self.changes_text = ""
        self.alerts = []
        self.snapshots = 0
        self.save_path = None
        self.saved_at = None
        self.state = None
        self.digest = ""
        self.briefing = ""
        self.briefing_at = None
        self.busy = False
        self.error = None
        self.updated = 0.0
        self.history = []  # [{date, kind, text, at}]
        self._proposer = None

    # -- loading -----------------------------------------------------------
    @property
    def proposer(self):
        """Staged-action queue; built on first use so the read path never needs it."""
        if self._proposer is None:
            from .actions import Proposer
            from .bridge import Bridge, MissionNames
            from .proposals import ProposalStore
            cfg = self.cfg
            self._proposer = Proposer(
                ProposalStore(getattr(cfg, "proposals_path", "") or None),
                Bridge(getattr(cfg, "bridge_url", "") or "http://127.0.0.1:8100"),
                MissionNames(self.names))
        return self._proposer

    def load(self, path, brief=None):
        """Parse a save and, unless told otherwise, brief on it."""
        with self.lock:
            self.busy = True
            self.error = None
        try:
            data = saves.read_save_when_settled(path)
            save = parse.Save(data)
            state = parse.extract(save, self.names, self.cfg.log_lines)
            text = digest_mod.render(state)
        except Exception as exc:  # noqa: BLE001 - surfaced in the UI
            with self.lock:
                self.error = f"{type(exc).__name__}: {exc}"
                self.busy = False
                self.updated = time.time()
            traceback.print_exc()
            return
        # Compare against the last snapshot of this campaign, then store this one.
        mtime = path.stat().st_mtime
        campaign = campaign_id(state)
        previous = self.store.previous(campaign, state.get("days_in_campaign") or 0)
        changes = diff_mod.diff_states(previous["state"] if previous else None, state)
        self.store.record(state, save_name=path.name, save_mtime=mtime)

        with self.lock:
            self.save_path = str(path)
            self.saved_at = datetime.fromtimestamp(mtime).isoformat(timespec="seconds")
            self.state = state
            self.digest = text
            self.campaign = campaign
            self.changes = changes
            self.changes_text = diff_mod.render(changes)
            self.alerts = diff_mod.alerts(changes, state)
            self.snapshots = self.store.count(campaign)
            self.updated = time.time()

        # Only interrupt on something that actually moved, never on the first
        # sighting of a campaign or a re-read of the same position.
        if changes and not diff_mod.is_empty(changes):
            title = f"{state['faction']['name']} — {state['date']}"
            self.notifier.dispatch(title, self.alerts)

        should_brief = self.cfg.auto_brief if brief is None else brief
        if should_brief:
            self.run_briefing()
        else:
            with self.lock:
                self.busy = False
                self.updated = time.time()

    def run_briefing(self):
        with self.lock:
            self.busy = True
            text = self.digest
            changes = self.changes_text
        if not text:
            with self.lock:
                self.busy = False
            return
        answer = self.assistant.brief(text, changes)
        with self.lock:
            self.briefing = answer
            self.briefing_at = datetime.now().isoformat(timespec="seconds")
            self.busy = False
            self.updated = time.time()
            self._remember("briefing", answer)

    def ask(self, question):
        with self.lock:
            text = self.digest
            changes = self.changes_text
            self.busy = True
        if not text:
            with self.lock:
                self.busy = False
            return "No save loaded yet."
        answer = self.assistant.ask(text, question, changes=changes)
        with self.lock:
            self.busy = False
            self.updated = time.time()
            self._remember("question", answer, question)
        return answer

    def _remember(self, kind, text, question=None):
        entry = {
            "kind": kind,
            "text": text,
            "question": question,
            "at": datetime.now().isoformat(timespec="seconds"),
            "date": (self.state or {}).get("date"),
        }
        self.history.insert(0, entry)
        del self.history[self.cfg.history_limit:]

    # -- snapshot for the UI ----------------------------------------------
    def snapshot(self, include_digest=True):
        with self.lock:
            state = self.state or {}
            faction = state.get("faction") or {}
            data = {
                "save": self.save_path.rsplit("/", 1)[-1] if self.save_path else None,
                "saved_at": self.saved_at,
                "date": state.get("date"),
                "day": state.get("days_in_campaign"),
                "faction": faction.get("name"),
                "resources": faction.get("resources"),
                "councilors": state.get("councilors"),
                "events": state.get("recent_events", [])[:12],
                "standings": state.get("earth_standings"),
                "briefing": self.briefing,
                "briefing_at": self.briefing_at,
                "busy": self.busy,
                "error": self.error,
                "updated": self.updated,
                "assistant": self.assistant.status(),
                "notify": self.notifier.status(),
                "history": self.history[:12],
                "changes": self.changes_text,
                "alerts": self.alerts,
                "resource_deltas": (self.changes or {}).get("resources") or {},
                "has_changes": not diff_mod.is_empty(self.changes),
                "campaign": self.campaign,
                "snapshots": self.snapshots,
            }
            if include_digest:
                data["digest"] = self.digest
            return data


class Watcher(threading.Thread):
    daemon = True

    def __init__(self, session):
        super().__init__(name="save-watcher")
        self.session = session
        self.watcher = saves.SaveWatcher(session.cfg.save_dir, session.cfg.poll_seconds)
        self.stop_event = threading.Event()

    def run(self):
        # Load whatever is already there, then only react to changes.
        first = self.watcher.check()
        if first:
            self.session.load(first)
        while not self.stop_event.wait(self.session.cfg.poll_seconds):
            try:
                path = self.watcher.check()
            except OSError:
                continue
            if path:
                self.session.load(path)

    def stop(self):
        self.stop_event.set()
