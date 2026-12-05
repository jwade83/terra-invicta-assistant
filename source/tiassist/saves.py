"""Locating, reading, and watching Terra Invicta save files."""

import gzip
import json
import time
from pathlib import Path

# Terra Invicta writes .gz saves by default (PlayerOptions: CompressSaves), but
# will write plain JSON when that option is turned off.
SAVE_SUFFIXES = (".gz", ".json")
IGNORED_NAMES = {"PlayerOptions.TIProfile", "steam_autocloud.vdf"}


def list_saves(save_dir):
    directory = Path(save_dir)
    if not directory.is_dir():
        return []
    saves = [
        p for p in directory.iterdir()
        if p.is_file() and p.suffix in SAVE_SUFFIXES and p.name not in IGNORED_NAMES
    ]
    return sorted(saves, key=lambda p: p.stat().st_mtime, reverse=True)


def newest_save(save_dir):
    saves = list_saves(save_dir)
    return saves[0] if saves else None


def read_save(path):
    """Decompress if needed and parse. Returns the raw save dict."""
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rb") as handle:
            raw = handle.read()
    else:
        raw = path.read_bytes()
    return json.loads(raw.decode("utf-8-sig", errors="replace"))


def read_save_when_settled(path, attempts=6, delay=0.75):
    """Read a save that the game may still be writing.

    The game writes the file in one pass, so a truncated read shows up as a
    decompression or JSON error. Retry a few times before giving up.
    """
    last_error = None
    for _ in range(attempts):
        try:
            return read_save(path)
        except (OSError, EOFError, ValueError) as exc:
            last_error = exc
            time.sleep(delay)
    raise last_error


class SaveWatcher:
    """Polls the save directory and yields the newest save when it changes."""

    def __init__(self, save_dir, poll_seconds=3.0):
        self.save_dir = Path(save_dir)
        self.poll_seconds = poll_seconds
        self.seen = None  # (path, mtime, size)

    def check(self):
        """Return the newest save path if it is new or changed, else None."""
        path = newest_save(self.save_dir)
        if path is None:
            return None
        stat = path.stat()
        fingerprint = (str(path), stat.st_mtime, stat.st_size)
        if fingerprint == self.seen:
            return None
        self.seen = fingerprint
        return path

    def prime(self):
        """Record the current newest save without reporting it as a change."""
        path = newest_save(self.save_dir)
        if path is not None:
            stat = path.stat()
            self.seen = (str(path), stat.st_mtime, stat.st_size)
        return path
