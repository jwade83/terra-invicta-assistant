"""The catalogue of things the assistant may propose, and the executor.

Each action knows how to describe itself in one line, how to fetch a preview
from the bridge at proposal time (so the player approves with the odds in
front of them), and how to execute once approved. Adding an action means
adding one entry here and one route in the plugin.
"""

from .bridge import BridgeError, BridgeOffline, describe_error


class Action:
    def __init__(self, name, summarize, execute, preview=None):
        self.name = name
        self.summarize = summarize
        self.execute = execute
        self.preview = preview


def _pct(x):
    try:
        return f"{round(float(x) * 100)}%"
    except (TypeError, ValueError):
        return "?"


def catalogue(bridge, mission_names):
    mn = mission_names

    def research_summary(p):
        return f"Set research slot {p['slot']} priority to {p['value']} (0–3)"

    def research_preview(p):
        return bridge.research()

    def preset_summary(p):
        return f"Apply priority preset '{p['preset']}' to {p['nation']} control point {p['control_point']}"

    def preset_preview(p):
        return bridge.control_points(p["nation"])

    def mission_summary(p):
        spend = p.get("spend") or 0
        tail = f" spending {spend:g}" if spend else ""
        return f"Assign {p['councilor']} to {mn.to_display.get(p['mission'], p['mission'])} on {p['target']}{tail}"

    def mission_preview(p):
        return bridge.odds(p["councilor"], p["mission"], p["target"], p.get("spend") or None)

    def clear_summary(p):
        return f"Clear {p['councilor']}'s current mission assignment"

    def confirm_summary(p):
        return "Confirm this phase's councilor mission assignments"

    def priorities_summary(p):
        pri = ", ".join(f"{k} {v}" for k, v in (p.get("priorities") or {}).items())
        return f"Set {p['nation']} control point {p['control_point']} priorities: {pri}"

    def abandon_summary(p):
        return f"Abandon all our control points in {p['nation']}" + (" (auto-renew)" if p.get("auto_renew") else "")

    RELATION_VERBS = {
        "end_rivalry": "End the rivalry between {n} and {t}",
        "propose_alliance": "Have {n} propose an alliance to {t}",
        "initiate_rivalry": "Have {n} declare {t} a rival",
        "end_alliance": "Have {n} end its alliance with {t}",
    }

    def relation_summary(p):
        verb = RELATION_VERBS.get(p.get("change"), "Change {n}'s relation with {t} ({change})")
        return verb.format(n=p["nation"], t=p["target"], change=p.get("change"))

    def relation_preview(p):
        """The target's row from the nation's diplomacy read, plus the cost, so
        the player approves knowing whether it auto-consents or goes to the AI."""
        d = bridge.diplomacy(p["nation"])
        want = (p["target"] or "").lower()
        rows = (d.get("rivals") or []) + (d.get("allies") or []) + (d.get("eligibleAllies") or [])
        hit = next((r for r in rows if want and want in (r.get("nation") or "").lower()), None)
        out = {"nation": d.get("nation"), "executiveOurs": d.get("executiveOurs"),
               "relationChangeCost": d.get("relationChangeCost"), "target": hit}
        if hit and "endRivalryChance" in hit and p.get("change") == "end_rivalry":
            out["chance"] = 1.0 if hit.get("autoConsent") else hit.get("endRivalryChance")
        if hit and "allianceChance" in hit and p.get("change") == "propose_alliance":
            out["chance"] = hit.get("allianceChance")
        return out

    def probe_summary(p):
        return f"Launch a prospector probe to {p['body']}"

    def probe_preview(p):
        d = bridge.launch_cost(p["body"], sites="-")
        return {"body": d.get("body"), "probe": d.get("probe"), "boost": d.get("boost")}

    def build_module_summary(p):
        where = p.get("pay", "auto")
        kind = "Upgrade to" if p.get("upgrade") else "Build"
        return f"{kind} {p['module']} at {p['hab']} (pay: {where})"

    def build_module_preview(p):
        d = bridge.hab_build_check(p["hab"], p["module"], p.get("upgrade", False))
        keep = ("hab", "module", "moduleName", "slot", "replacesExisting", "replaces",
                "power", "crew", "fromEarth", "inSpace", "ok", "blockers")
        return {k: d.get(k) for k in keep}

    def invest_summary(p):
        return f"Direct-invest {p['ips']:g} investment points into {p['priority']} in {p['nation']}"

    def invest_preview(p):
        d = bridge.invest_check(p["nation"], p["priority"])
        row = (d.get("priorities") or [None])[0]
        return {"remainingThisYear": d.get("remainingThisYear"), "row": row,
                "totalCost": [{"resource": c["resource"], "amount": round(c["amount"] * float(p["ips"]), 1)} for c in (row or {}).get("pricePerIP", [])]}

    def augment_summary(p):
        what = f"+1 {p['stat']}" if p.get("stat") else f"trait {p.get('trait')}"
        return f"Augment {p['councilor']}: {what}"

    def augment_preview(p):
        d = bridge.augments(p["councilor"])
        want_stat = (p.get("stat") or "").lower(); want_trait = (p.get("trait") or "").lower()
        hit = next((o for o in d.get("options", []) if (want_stat and (o.get("stat") or "").lower() == want_stat)
                    or (want_trait and want_trait in ((o.get("traitGain") or "") + " " + (o.get("traitGainName") or "") + " " + (o.get("traitLoseName") or "")).lower())), None)
        return {"xp": d.get("xp"), "capContribution": d.get("capContribution"), "option": hit}

    def recruit_summary(p):
        return f"Recruit {p['councilor']} to the council"

    def recruit_preview(p):
        d = bridge.recruits()
        want = (p["councilor"] or "").lower()
        hit = next((c for c in d.get("candidates", []) if want in (c.get("name") or "").lower()), None)
        return {"councilSize": d.get("councilSize"), "maxCouncilSize": d.get("maxCouncilSize"), "emptySlots": d.get("emptySlots"), "candidate": hit}

    def project_summary(p):
        return f"Put project {p['project']} into research slot {p['slot']}"

    def project_preview(p):
        d = bridge.selectable_projects(p["slot"])
        want = (p["project"] or "").lower().replace("project_", "")
        hit = next((r for r in d.get("selectable", []) if want in r["project"].lower() or want in r["name"].lower()), None)
        return {"slot": next((x for x in d.get("slots", []) if x["slot"] == int(p["slot"])), None), "match": hit, "selectableCount": d.get("count")}

    def buy_summary(p):
        return f"Buy org {p['org']} for {p.get('councilor') or 'the faction pool'}"

    def buy_preview(p):
        return bridge.org_check(p["org"], p.get("councilor") or None)

    def sell_summary(p):
        return f"Sell org {p['org']} from {p.get('councilor') or 'the faction pool'}"

    def permanent_summary(p):
        return f"Turn {'on' if p.get('on', True) else 'off'} permanent assignment for {p['councilor']}"

    def defense_summary(p):
        return f"Turn {'on' if p.get('on', True) else 'off'} permanent defense mode for {p['councilor']}"

    return {
        "set_research_priority": Action(
            "set_research_priority", research_summary,
            lambda p: bridge.set_research_priority(p["slot"], p["value"]), research_preview),
        "apply_nation_preset": Action(
            "apply_nation_preset", preset_summary,
            lambda p: bridge.apply_nation_preset(p["nation"], p["control_point"], p["preset"]), preset_preview),
        "set_nation_priorities": Action(
            "set_nation_priorities", priorities_summary,
            lambda p: bridge.set_nation_priorities(p["nation"], p["control_point"], p["priorities"]), preset_preview),
        "abandon_nation": Action(
            "abandon_nation", abandon_summary,
            lambda p: bridge.abandon_nation(p["nation"], p.get("auto_renew", False)), preset_preview),
        "assign_mission": Action(
            "assign_mission", mission_summary,
            lambda p: bridge.assign_mission(p["councilor"], p["mission"], p["target"], p.get("spend") or 0), mission_preview),
        "clear_mission": Action(
            "clear_mission", clear_summary, lambda p: bridge.clear_mission(p["councilor"])),
        "confirm_missions": Action(
            "confirm_missions", confirm_summary, lambda p: bridge.confirm_missions()),
        "launch_probe": Action(
            "launch_probe", probe_summary,
            lambda p: bridge.launch_probe(p["body"]), probe_preview),
        "build_hab_module": Action(
            "build_hab_module", build_module_summary,
            lambda p: bridge.build_hab_module(p["hab"], p["module"], p.get("pay", "auto"), p.get("upgrade", False)),
            build_module_preview),
        "direct_invest": Action(
            "direct_invest", invest_summary,
            lambda p: bridge.invest(p["nation"], p["priority"], p["ips"]), invest_preview),
        "augment_councilor": Action(
            "augment_councilor", augment_summary,
            lambda p: bridge.augment(p["councilor"], p.get("stat") or None, p.get("trait") or None), augment_preview),
        "recruit_councilor": Action(
            "recruit_councilor", recruit_summary,
            lambda p: bridge.recruit(p["councilor"]), recruit_preview),
        "set_project": Action(
            "set_project", project_summary,
            lambda p: bridge.set_project(p["slot"], p["project"]), project_preview),
        "buy_org": Action(
            "buy_org", buy_summary,
            lambda p: bridge.buy_org(p["org"], p.get("councilor") or None), buy_preview),
        "sell_org": Action(
            "sell_org", sell_summary,
            lambda p: bridge.sell_org(p["org"], p.get("councilor") or None)),
        "relation_change": Action(
            "relation_change", relation_summary,
            lambda p: bridge.relation_change(p["nation"], p["target"], p["change"]), relation_preview),
        "set_permanent_assignment": Action(
            "set_permanent_assignment", permanent_summary,
            lambda p: bridge.set_permanent_assignment(p["councilor"], p.get("on", True))),
        "set_defense_mode": Action(
            "set_defense_mode", defense_summary,
            lambda p: bridge.set_defense_mode(p["councilor"], p.get("on", True))),
    }


class Proposer:
    """Creates proposals with a live preview, and executes approved ones."""

    def __init__(self, store, bridge, mission_names):
        self.store = store
        self.bridge = bridge
        self.actions = catalogue(bridge, mission_names)
        self.mission_names = mission_names

    def propose(self, action, **params):
        act = self.actions.get(action)
        if act is None:
            raise KeyError(f"unknown action {action!r}; have {', '.join(self.actions)}")
        if "mission" in params:
            params["mission"] = self.mission_names.resolve(params["mission"])
        preview = None
        if act.preview:
            try:
                preview = self.mission_names.decorate(act.preview(params))
            except (BridgeError, BridgeOffline) as e:
                # A preview that fails is itself information: surface it and
                # let the player decide whether to approve blind.
                preview = {"previewError": describe_error(e)}
        # Flat-cost missions (no slider) have a one-row table whose cost is
        # what the game deducts; the proposal must carry it as the spend.
        if action == "assign_mission" and isinstance(preview, dict):
            table = preview.get("table") or []
            if len(table) == 1 and not params.get("spend") and table[0].get("cost"):
                params["spend"] = table[0]["cost"]
        summary = act.summarize(params)
        if isinstance(preview, dict) and "chance" in preview:
            summary += f" — {_pct(preview['chance'])} success"
        return self.store.create(action, params, summary, preview)

    def approve(self, pid):
        p = self.store.decide(pid, True)
        act = self.actions[p["action"]]
        try:
            result = self.mission_names.decorate(act.execute(p["params"]))
            return self.store.finish(pid, True, result)
        except Exception as e:  # bridge offline, game refused, anything
            return self.store.finish(pid, False, describe_error(e))

    def reject(self, pid):
        return self.store.decide(pid, False)
