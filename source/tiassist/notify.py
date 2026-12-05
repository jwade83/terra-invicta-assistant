"""Push alerts off the second screen and onto something that interrupts you.

Two channels, both optional:

- desktop: a libnotify banner on this machine (`notify-send`).
- discord: a webhook post, which reaches the Discord app on a phone as a push
  notification. Note that Discord's in-game overlay is Windows-only, so on
  Linux this is a second-device channel rather than something drawn over the
  game.
"""

import json
import shutil
import subprocess
import urllib.error
import urllib.request

URGENCY = {"high": "critical", "good": "normal", "info": "normal", "low": "low"}
COLORS = {"high": 0xEC2100, "good": 0x85B260, "info": 0x1589FF, "low": 0x5C6572}


class DesktopChannel:
    name = "desktop"

    def __init__(self, cfg):
        self.binary = shutil.which("notify-send")
        self.available = bool(self.binary)
        self.error = None if self.available else "notify-send is not installed"

    def send(self, title, alerts):
        if not self.available or not alerts:
            return False
        top = alerts[0]
        body_lines = [f"{a['what']}" for a in alerts[:5]]
        if len(alerts) > 5:
            body_lines.append(f"and {len(alerts) - 5} more")
        try:
            subprocess.run(
                [self.binary, "--app-name=Terra Invicta",
                 f"--urgency={URGENCY.get(top['level'], 'normal')}",
                 "--expire-time=12000", title, "\n".join(body_lines)],
                check=False, capture_output=True, timeout=10,
            )
            return True
        except (OSError, subprocess.SubprocessError):
            return False


class DiscordChannel:
    name = "discord"

    def __init__(self, cfg):
        self.url = (cfg.notify_discord_webhook or "").strip()
        self.available = bool(self.url)
        self.error = None if self.available else "no webhook URL configured"

    def send(self, title, alerts):
        if not self.available or not alerts:
            return False
        top = alerts[0]
        lines = []
        for alert in alerts[:10]:
            mark = {"high": "🔴", "good": "🟢", "info": "🔵"}.get(alert["level"], "⚪")
            why = f" — {alert['why']}" if alert["why"] else ""
            lines.append(f"{mark} **{alert['what']}**{why}")
        if len(alerts) > 10:
            lines.append(f"_and {len(alerts) - 10} more_")
        payload = {
            "username": "Terra Invicta",
            "embeds": [{
                "title": title,
                "description": "\n".join(lines)[:4000],
                "color": COLORS.get(top["level"], 0x5C6572),
            }],
        }
        request = urllib.request.Request(
            self.url, data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=20):
                return True
        except (urllib.error.URLError, TimeoutError, OSError):
            return False


class Notifier:
    def __init__(self, cfg):
        self.cfg = cfg
        self.channels = []
        if cfg.notify_desktop:
            self.channels.append(DesktopChannel(cfg))
        if cfg.notify_discord_webhook:
            self.channels.append(DiscordChannel(cfg))

    def levels(self):
        wanted = (self.cfg.notify_levels or "high").split(",")
        return {level.strip() for level in wanted if level.strip()}

    def dispatch(self, title, alerts):
        """Send the alerts that clear the configured level. Returns channels used."""
        wanted = self.levels()
        selected = [a for a in alerts if a["level"] in wanted]
        if not selected:
            return []
        used = []
        for channel in self.channels:
            if channel.available and channel.send(title, selected):
                used.append(channel.name)
        return used

    def status(self):
        return [{"name": c.name, "available": c.available, "error": c.error}
                for c in self.channels] or [{"name": "none", "available": False,
                                             "error": "no channels enabled"}]
