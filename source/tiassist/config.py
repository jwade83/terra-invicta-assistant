"""Configuration and path discovery for the Terra Invicta assistant."""

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path

STEAM_ROOTS = [
    Path.home() / ".steam/debian-installation/steamapps",
    Path.home() / ".steam/steam/steamapps",
    Path.home() / ".local/share/Steam/steamapps",
]
APP_ID = "1176470"
CONFIG_PATH = Path.home() / ".config/tiassist/config.json"


def find_game_dir():
    for root in STEAM_ROOTS:
        candidate = root / "common/Terra Invicta"
        if (candidate / "TerraInvicta.exe").exists():
            return candidate
    return None


def find_save_dir():
    for root in STEAM_ROOTS:
        prefix = root / "compatdata" / APP_ID / "pfx/drive_c/users/steamuser"
        candidate = prefix / "Documents/My Games/TerraInvicta/Saves"
        if candidate.is_dir():
            return candidate
    # Native or Windows-style fallback
    candidate = Path.home() / "Documents/My Games/TerraInvicta/Saves"
    return candidate if candidate.is_dir() else None


def find_player_log():
    for root in STEAM_ROOTS:
        prefix = root / "compatdata" / APP_ID / "pfx/drive_c/users/steamuser"
        candidate = prefix / "AppData/LocalLow/Pavonis Interactive/TerraInvicta/Player.log"
        if candidate.exists():
            return candidate
    return None


@dataclass
class Config:
    game_dir: str = ""
    save_dir: str = ""
    language: str = "en"
    host: str = "0.0.0.0"
    port: int = 8099
    poll_seconds: float = 3.0
    # LLM backend: "claude-code", "anthropic", "openai-compatible", or "none"
    # "claude-code" shells out to the Claude Code CLI and uses its existing
    # login, so it needs no API key and draws on the Claude subscription.
    backend: str = "claude-code"
    claude_bin: str = "claude"
    claude_model: str = "opus"
    claude_timeout: int = 300
    model: str = "claude-opus-5"
    effort: str = "high"
    max_tokens: int = 8000
    # Only used when backend == "openai-compatible" (Ollama, Open WebUI, ...)
    openai_base_url: str = "http://127.0.0.1:11434/v1"
    openai_model: str = "qwen2.5:7b"
    openai_api_key: str = "ollama"
    # Automatically brief on every new save; off means briefings are on demand
    auto_brief: bool = True
    # Player-facing tone knobs
    spoiler_level: str = "no-spoilers"  # no-spoilers | mild | full
    experience: str = "new"  # new | returning | veteran
    log_lines: int = 25
    # Snapshot database; empty means the default under ~/.local/share/tiassist
    db_path: str = ""
    # Alert delivery
    notify_desktop: bool = True
    notify_discord_webhook: str = ""
    # Comma-separated subset of: high, good, info, low
    notify_levels: str = "high"
    history_limit: int = 40
    # In-game bridge plugin (plugin/TIAssistBridge); loopback only
    bridge_url: str = "http://127.0.0.1:8100"
    # Staged-action store; empty means ~/.local/share/tiassist/proposals.db
    proposals_path: str = ""

    @classmethod
    def load(cls):
        data = {}
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text())
        cfg = cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        if not cfg.game_dir:
            found = find_game_dir()
            cfg.game_dir = str(found) if found else ""
        if not cfg.save_dir:
            found = find_save_dir()
            cfg.save_dir = str(found) if found else ""
        return cfg

    def save(self):
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(asdict(self), indent=2) + "\n")

    @property
    def localization_dir(self):
        return Path(self.game_dir) / "TerraInvicta_Data/StreamingAssets/Localization" / self.language

    @property
    def templates_dir(self):
        return Path(self.game_dir) / "TerraInvicta_Data/StreamingAssets/Templates"


def api_key():
    """Resolve an Anthropic key from the environment or a key file."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key:
        return key.strip()
    for path in (Path.home() / ".config/tiassist/anthropic_key",
                 Path.home() / ".config/anthropic/key"):
        if path.exists():
            return path.read_text().strip()
    return None
