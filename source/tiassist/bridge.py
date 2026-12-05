"""Client for the in-game bridge plugin (plugin/TIAssistBridge).

The plugin listens on loopback inside the running game and answers from the
Unity main thread. Phase 1 is read-only: councilors, their possible missions
and targets, and mission success odds computed by the game's own resolution
code — the same numbers the in-game tooltip shows.

Everything here degrades cleanly when the game is not running: callers get a
BridgeOffline with a one-line explanation rather than a socket traceback.
"""

import json
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_URL = "http://127.0.0.1:8100"


class BridgeOffline(RuntimeError):
    """The game is not running, or the bridge plugin did not load."""


class BridgeError(RuntimeError):
    """The bridge answered with an error (bad name, no campaign loaded, ...)."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Bridge:
    def __init__(self, base_url=DEFAULT_URL, timeout=20.0):
        self.base_url = (base_url or DEFAULT_URL).rstrip("/")
        self.timeout = timeout

    def _get(self, path, **params):
        query = {k: v for k, v in params.items() if v is not None and v != ""}
        url = self.base_url + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode("utf-8"))
                message = body.get("error") or str(body)
            except Exception:
                message = e.reason
            raise BridgeError(e.code, message) from None
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
            raise BridgeOffline(
                f"Bridge not reachable at {self.base_url} — is Terra Invicta running "
                f"with the TIAssist Bridge plugin loaded? ({e})"
            ) from None

    # ---- phase 1: read-only ----

    def ping(self):
        return self._get("/ping")

    def state(self):
        return self._get("/state")

    def councilors(self):
        return self._get("/councilors")

    def missions(self, councilor):
        return self._get("/missions", councilor=councilor)

    def options(self, councilor, target):
        return self._get("/options", councilor=councilor, target=target)

    def odds(self, councilor, mission, target, spend=None):
        return self._get("/odds", councilor=councilor, mission=mission,
                         target=target, spend=spend)

    def orgs(self):
        """Live org market, holdings per councilor, and unassigned orgs."""
        return self._get("/orgs")

    def finance(self):
        """Monthly income breakdown per resource and the control point cap ledger."""
        return self._get("/finance")

    def habs(self):
        """Our stations and bases with every module and its build state."""
        return self._get("/habs")

    def research_full(self):
        """Named tech slots with progress, our project slots, and everything pickable now."""
        return self._get("/research/full")

    def research(self):
        return self._get("/research")

    def selectable_projects(self, slot=None):
        """What the game's project picker offers for a slot (or the best empty slot)."""
        return self._get("/research/selectable", slot=slot)

    def set_project(self, slot, project):
        """Put a project into a slot — the picker's Select Project button."""
        return self._post("/research/project", slot=int(slot), project=project)

    def presets(self):
        return self._get("/presets")

    def control_points(self, nation):
        return self._get("/nation/controlpoints", nation=nation)

    def diplomacy(self, nation):
        """A nation's relations: rivals (with end-rivalry eligibility and the
        game's agree chance), allies, wars, federation, eligible new allies and
        rivals, and the faction-level relationship-change cost."""
        return self._get("/nation/diplomacy", nation=nation)

    # ---- phases 2–4: writes. Only the executor calls these, after approval. ----

    def _post(self, path, **body):
        data = json.dumps({k: v for k, v in body.items() if v is not None}).encode("utf-8")
        req = urllib.request.Request(self.base_url + path, data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                message = json.loads(e.read().decode("utf-8")).get("error") or e.reason
            except Exception:
                message = e.reason
            raise BridgeError(e.code, message) from None
        except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
            raise BridgeOffline(f"Bridge not reachable at {self.base_url} ({e})") from None

    def set_research_priority(self, slot, value):
        return self._post("/research/priority", slot=int(slot), value=int(value))

    def apply_nation_preset(self, nation, control_point, preset):
        return self._post("/nation/preset", nation=nation, controlPoint=int(control_point), preset=preset)

    def assign_mission(self, councilor, mission, target, spend=0):
        return self._post("/mission/assign", councilor=councilor, mission=mission, target=target, spend=float(spend or 0))

    def set_nation_priorities(self, nation, control_point, priorities):
        return self._post("/nation/priorities", nation=nation, controlPoint=int(control_point), priorities=dict(priorities))

    def abandon_nation(self, nation, auto_renew=False):
        return self._post("/nation/abandon", nation=nation, autoRenew=bool(auto_renew))

    def launch_cost(self, body, sites=None, modules=None):
        """The game's own Earth launch costs for a body's probe, outpost core and modules at named sites."""
        return self._get("/space/launchcost", body=body, sites=sites, modules=modules)

    def launch_probe(self, body):
        """Launch a prospector probe to a body — the body's Launch Prospector Probe operation."""
        return self._post("/space/probe", body=body)

    def hab_build_check(self, hab, module, upgrade=False):
        """Price and validate a hab module before building: slot the game would use,
        cost from Earth vs from the stockpile, power and crew, and any blockers."""
        return self._post("/hab/build/check", hab=hab, module=module, upgrade=upgrade)

    def build_hab_module(self, hab, module, pay="auto", upgrade=False):
        """Start construction of a module at one of our habs (BuildHabModuleAction).
        pay: "earth", "space" (stockpile, Boost covers the shortfall) or "auto"."""
        return self._post("/hab/build", hab=hab, module=module, pay=pay, upgrade=upgrade)

    def invest_check(self, nation, priority=None):
        """Direct investment: annual cap, points remaining this year, and per-priority price per point."""
        return self._get("/nation/invest/check", nation=nation, priority=priority)

    def invest(self, nation, priority, ips):
        """Buy investment points into a nation's priority — the nation panel's Invest button."""
        return self._post("/nation/invest", nation=nation, priority=priority, ips=float(ips))

    def augments(self, councilor):
        """The councilor's augment options: +1 attribute or a trait, with XP and resource costs."""
        return self._get("/councilor/augments", councilor=councilor)

    def augment(self, councilor, stat=None, trait=None):
        return self._post("/councilor/augment", councilor=councilor, stat=stat, trait=trait)

    def recruits(self):
        """Recruit candidates with attributes, cap contribution, missions and hire cost; council size."""
        return self._get("/recruits")

    def recruit(self, councilor):
        return self._post("/recruit", councilor=councilor)

    def org_check(self, org, councilor=None):
        """Cost, affordability, and a councilor's eligibility and capacity for an org."""
        return self._get("/orgs/check", org=org, councilor=councilor)

    def buy_org(self, org, councilor=None):
        """Buy an org from the market for a councilor (or into the pool when None)."""
        return self._post("/orgs/buy", org=org, councilor=councilor)

    def sell_org(self, org, councilor=None):
        return self._post("/orgs/sell", org=org, councilor=councilor)

    def relation_change(self, nation, target, change):
        """Faction-level relation change from `nation` toward `target`:
        end_rivalry, propose_alliance, initiate_rivalry or end_alliance.
        Same call the nation panel's Accept button makes."""
        return self._post("/nation/relation", nation=nation, target=target, change=change)

    def quicksave(self):
        """Write the game's Quicksave, the same call the F5 hotkey makes."""
        return self._post("/save", ok=True)

    def continue_game(self):
        """Load the most recent save from the main menu — the Continue button."""
        return self._post("/continue")

    def clear_mission(self, councilor):
        return self._post("/mission/clear", councilor=councilor)

    def confirm_missions(self):
        return self._post("/mission/confirm")

    def set_permanent_assignment(self, councilor, on=True):
        """Repeat this councilor's current mission every phase — the councilor screen's permanent toggle."""
        return self._post("/councilor/permanent", councilor=councilor, on=bool(on))

    def set_defense_mode(self, councilor, on=True):
        return self._post("/councilor/defensemode", councilor=councilor, on=bool(on))


class MissionNames:
    """Translate mission ids both ways using the game's localization table.

    The bridge speaks the game's internal ids (`GainInfluence`); players and
    the digest speak display names ("Control Nation"). Built from any
    `*Mission*.displayName.<id>=<name>` entry, so it survives the exact
    template kind being named differently.
    """

    def __init__(self, names):
        self.to_display = {}
        self.to_id = {}
        for key, value in getattr(names, "entries", {}).items():
            kind, _, rest = key.partition(".displayName.")
            if not rest or "Mission" not in kind:
                continue
            self.to_display.setdefault(rest, value)
            self.to_id.setdefault(value.lower(), rest)

    def resolve(self, text):
        """Display name or id in, id out; unknown text passes through."""
        if not text:
            return text
        if text in self.to_display:
            return text
        return self.to_id.get(text.lower(), text)

    def decorate(self, obj):
        """Add `missionName` beside every `mission` id in a bridge result."""
        if isinstance(obj, dict):
            out = {}
            for k, v in obj.items():
                out[k] = self.decorate(v)
                if k == "mission" and isinstance(v, str) and v in self.to_display:
                    out["missionName"] = self.to_display[v]
            return out
        if isinstance(obj, list):
            return [self.decorate(x) for x in obj]
        return obj


def describe_error(exc):
    """One line for tool output, whichever way the bridge failed."""
    if isinstance(exc, BridgeOffline):
        return str(exc)
    if isinstance(exc, BridgeError):
        return f"Bridge error {exc.status}: {exc}"
    return f"Bridge failure: {exc}"
