"""Compare two campaign states and describe what actually moved.

A restatement of the current board is cheap; knowing that the Servants took a
seat in Türkiye while your Influence fell is what makes advice worth reading.
"""

# Nation statistics worth reporting, with the change needed before they count.
NATION_THRESHOLDS = {
    "unrest": 0.25,
    "cohesion": 0.25,
    "democracy": 0.25,
    "education": 0.25,
    "inequality": 0.25,
    "sustainability": 0.02,
    "militaryTechLevel": 0.1,
    "GDP": None,  # relative, handled separately
}
GDP_RELATIVE_THRESHOLD = 0.01  # 1%


def _by_name(items, key="name"):
    return {item[key]: item for item in items or [] if item.get(key)}


def _round(value, places=2):
    return round(value, places) if isinstance(value, float) else value


def _numeric_deltas(before, after, threshold=1e-6):
    out = {}
    for key in sorted(set(before or {}) | set(after or {})):
        old = (before or {}).get(key, 0) or 0
        new = (after or {}).get(key, 0) or 0
        if not isinstance(old, (int, float)) or not isinstance(new, (int, float)):
            continue
        if abs(new - old) > threshold:
            out[key] = {"from": _round(old), "to": _round(new), "delta": _round(new - old)}
    return out


def _councilor_changes(old, new):
    changes = []
    old_mission = (old.get("active_mission") or {}).get("mission")
    new_mission = (new.get("active_mission") or {}).get("mission")
    old_target = (old.get("active_mission") or {}).get("target")
    new_target = (new.get("active_mission") or {}).get("target")
    if (old_mission, old_target) != (new_mission, new_target):
        if new_mission:
            target = f" on {new_target}" if new_target else ""
            changes.append(f"now running {new_mission}{target}")
        else:
            changes.append(f"finished {old_mission}" if old_mission else "went idle")

    if old.get("location") != new.get("location"):
        changes.append(f"moved {old.get('location')} → {new.get('location')}")
    if old.get("status") != new.get("status"):
        changes.append(f"status {old.get('status')} → {new.get('status')}")

    gained = [o for o in new.get("orgs") or [] if o not in (old.get("orgs") or [])]
    lost = [o for o in old.get("orgs") or [] if o not in (new.get("orgs") or [])]
    if gained:
        changes.append(f"gained org {', '.join(gained)}")
    if lost:
        changes.append(f"lost org {', '.join(lost)}")

    xp_delta = (new.get("xp") or 0) - (old.get("xp") or 0)
    if xp_delta:
        changes.append(f"XP {old.get('xp')} → {new.get('xp')}")

    for attribute, value in (new.get("attributes") or {}).items():
        was = (old.get("attributes") or {}).get(attribute)
        if was is not None and value != was:
            changes.append(f"{attribute} {was} → {value}")

    new_traits = [t for t in new.get("traits") or [] if t not in (old.get("traits") or [])]
    if new_traits:
        changes.append(f"new trait {', '.join(new_traits)}")
    return changes


def _nation_changes(old, new):
    changes = []
    old_stats, new_stats = old.get("stats") or {}, new.get("stats") or {}
    for stat, threshold in NATION_THRESHOLDS.items():
        was, now = old_stats.get(stat), new_stats.get(stat)
        if was is None or now is None:
            continue
        if stat == "GDP":
            if was and abs(now - was) / was > GDP_RELATIVE_THRESHOLD:
                changes.append(f"GDP ${_round(was, 1)}B → ${_round(now, 1)}B")
        elif abs(now - was) >= threshold:
            changes.append(f"{stat} {_round(was)} → {_round(now)}")

    if old.get("at_war") != new.get("at_war"):
        changes.append("went to war" if new.get("at_war") else "war ended")
    if old.get("space_program") != new.get("space_program"):
        changes.append("started a spaceflight programme" if new.get("space_program")
                       else "lost its spaceflight programme")
    if old.get("nuclear_program") != new.get("nuclear_program"):
        changes.append("started a nuclear programme" if new.get("nuclear_program")
                       else "lost its nuclear programme")
    if (old.get("nukes") or 0) != (new.get("nukes") or 0):
        changes.append(f"nukes {old.get('nukes')} → {new.get('nukes')}")

    old_holders = old.get("control_point_holders") or {}
    new_holders = new.get("control_point_holders") or {}
    for holder in sorted(set(old_holders) | set(new_holders)):
        was, now = old_holders.get(holder, 0), new_holders.get(holder, 0)
        if was != now and holder != "unclaimed":
            changes.append(f"{holder} control points {was} → {now}")
    return changes


def diff_states(before, after):
    """Return a structured description of what changed between two states."""
    if not before:
        return None

    old_day = before.get("days_in_campaign") or 0
    new_day = after.get("days_in_campaign") or 0

    old_councilors = _by_name(before.get("councilors"))
    new_councilors = _by_name(after.get("councilors"))
    councilor_changes = []
    for name, councilor in new_councilors.items():
        if name in old_councilors:
            changes = _councilor_changes(old_councilors[name], councilor)
            if changes:
                councilor_changes.append({"name": name, "changes": changes})

    old_points = {p["label"] for p in before.get("control_points") or [] if p.get("label")}
    new_points = {p["label"] for p in after.get("control_points") or [] if p.get("label")}

    old_nations = _by_name(before.get("nations"))
    nation_changes = []
    for name, nation in _by_name(after.get("nations")).items():
        if name in old_nations:
            changes = _nation_changes(old_nations[name], nation)
            if changes:
                nation_changes.append({"name": name, "changes": changes})

    old_research = before.get("research") or {}
    new_research = after.get("research") or {}
    old_objectives = before.get("objectives") or {}
    new_objectives = after.get("objectives") or {}
    old_open = {o["name"] for o in old_objectives.get("unlocked") or []}
    new_open = {o["name"] for o in new_objectives.get("unlocked") or []}

    old_sites = {s["region"] for s in (before.get("aliens") or {}).get("known_sites") or []}
    new_sites = {s["region"] for s in (after.get("aliens") or {}).get("known_sites") or []}

    seen_events = set(before.get("recent_events") or [])
    new_events = [e for e in after.get("recent_events") or [] if e not in seen_events]

    return {
        "from_date": before.get("date"),
        "to_date": after.get("date"),
        "elapsed_days": new_day - old_day,
        "reloaded": new_day < old_day,
        "resources": _numeric_deltas((before.get("faction") or {}).get("resources"),
                                     (after.get("faction") or {}).get("resources"), 0.01),
        "councilors": {
            "joined": sorted(set(new_councilors) - set(old_councilors)),
            "left": sorted(set(old_councilors) - set(new_councilors)),
            "changed": councilor_changes,
        },
        "control_points": {
            "gained": sorted(new_points - old_points),
            "lost": sorted(old_points - new_points),
        },
        "standings": _numeric_deltas(before.get("earth_standings"),
                                     after.get("earth_standings")),
        "research": {
            "techs_finished": [t for t in new_research.get("finished_techs") or []
                               if t not in (old_research.get("finished_techs") or [])],
            "projects_finished": [p for p in new_research.get("recent_projects") or []
                                  if p not in (old_research.get("recent_projects") or [])],
            "newly_available": [p for p in new_research.get("available_projects") or []
                                if p not in (old_research.get("available_projects") or [])],
        },
        "objectives": {
            "newly_unlocked": sorted(new_open - old_open),
            "newly_completed": [o for o in new_objectives.get("completed") or []
                                if o not in (old_objectives.get("completed") or [])],
        },
        "nations": nation_changes,
        "aliens": {
            "new_sites": sorted(new_sites - old_sites),
            "hate_delta": _round((after.get("aliens") or {}).get("alien_hate_of_us", 0)
                                 - (before.get("aliens") or {}).get("alien_hate_of_us", 0)),
        },
        "world": _numeric_deltas(before.get("world"), after.get("world"), 0.05),
        "new_events": new_events,
    }


def is_empty(changes):
    if not changes:
        return True
    for key in ("resources", "standings", "world"):
        if changes.get(key):
            return False
    councilors = changes.get("councilors") or {}
    if councilors.get("joined") or councilors.get("left") or councilors.get("changed"):
        return False
    points = changes.get("control_points") or {}
    if points.get("gained") or points.get("lost"):
        return False
    research = changes.get("research") or {}
    if any(research.get(k) for k in ("techs_finished", "projects_finished", "newly_available")):
        return False
    objectives = changes.get("objectives") or {}
    if objectives.get("newly_unlocked") or objectives.get("newly_completed"):
        return False
    if changes.get("nations") or changes.get("new_events"):
        return False
    aliens = changes.get("aliens") or {}
    return not (aliens.get("new_sites") or aliens.get("hate_delta"))


def _signed(value):
    return f"+{value}" if isinstance(value, (int, float)) and value > 0 else str(value)


def render(changes):
    """Markdown change report, for the model and for the player."""
    if not changes:
        return "## Since the last save\n\nFirst save seen this campaign — nothing to compare against yet."
    if is_empty(changes):
        return (f"## Since the last save\n\nNo material change between {changes['from_date']} "
                f"and {changes['to_date']}.")

    out = [f"## Since the last save ({changes['from_date']} → {changes['to_date']}, "
           f"{changes['elapsed_days']} days)"]
    if changes["reloaded"]:
        out.append("")
        out.append("**An earlier save was loaded — the campaign moved backwards.**")
    out.append("")

    def section(title, lines):
        if lines:
            out.append(f"**{title}**")
            out.extend(lines)
            out.append("")

    section("Resources", [f"- {k}: {v['from']} → {v['to']} ({_signed(v['delta'])})"
                          for k, v in changes["resources"].items()])

    councilors = changes["councilors"]
    lines = []
    for name in councilors["joined"]:
        lines.append(f"- {name} joined the council")
    for name in councilors["left"]:
        lines.append(f"- {name} is gone from the council")
    for entry in councilors["changed"]:
        lines.append(f"- {entry['name']}: {'; '.join(entry['changes'])}")
    section("Councilors", lines)

    points = changes["control_points"]
    section("Control points", [f"- Took {p}" for p in points["gained"]]
            + [f"- Lost {p}" for p in points["lost"]])

    section("Earth standings", [f"- {k}: {_signed(v['delta'])} (now {v['to']})"
                                for k, v in changes["standings"].items()])

    research = changes["research"]
    section("Research", [f"- Tech finished: {t}" for t in research["techs_finished"]]
            + [f"- Project finished: {p}" for p in research["projects_finished"]]
            + [f"- Newly available: {p}" for p in research["newly_available"]])

    objectives = changes["objectives"]
    section("Objectives", [f"- Completed: {o}" for o in objectives["newly_completed"]]
            + [f"- New: {o}" for o in objectives["newly_unlocked"]])

    section("Nations", [f"- {n['name']}: {'; '.join(n['changes'])}" for n in changes["nations"]])

    aliens = changes["aliens"]
    lines = [f"- New alien site: {s}" for s in aliens["new_sites"]]
    if aliens["hate_delta"]:
        lines.append(f"- Alien hostility toward us: {_signed(aliens['hate_delta'])}")
    section("Aliens", lines)

    section("World", [f"- {k}: {v['from']} → {v['to']} ({_signed(v['delta'])})"
                      for k, v in changes["world"].items()])

    section("New log entries", [f"- {e}" for e in changes["new_events"]])
    return "\n".join(out).rstrip()


# --------------------------------------------------------------------------
# Alerts: the handful of lines worth interrupting someone mid-game for.
# --------------------------------------------------------------------------

LEVEL_ORDER = {"high": 0, "good": 1, "info": 2, "low": 3}


def _alert(level, what, why=""):
    return {"level": level, "what": what, "why": why}


def alerts(changes, state=None):
    """Discrete, rankable alerts from a change report plus standing conditions.

    Change-derived alerts say what moved. Standing alerts say what is wrong
    right now regardless of movement — an idle councilor is worth flagging on
    every save, not only the save where they went idle.
    """
    out = []

    if changes and not is_empty(changes):
        if changes.get("reloaded"):
            out.append(_alert("info", "An earlier save was loaded",
                              "the campaign moved backwards"))

        points = changes.get("control_points") or {}
        for label in points.get("lost") or []:
            out.append(_alert("high", f"Lost {label}", "a seat of national power is gone"))
        for label in points.get("gained") or []:
            out.append(_alert("good", f"Took {label}"))

        councilors = changes.get("councilors") or {}
        for name in councilors.get("left") or []:
            out.append(_alert("high", f"{name} is gone from the council",
                              "a councilor is your scarcest resource"))
        for name in councilors.get("joined") or []:
            out.append(_alert("good", f"{name} joined the council"))
        for entry in councilors.get("changed") or []:
            for note in entry["changes"]:
                if note.startswith("status "):
                    out.append(_alert("high", f"{entry['name']}: {note}"))

        # A rival pulling ahead is the change most easily missed.
        for faction, movement in (changes.get("standings") or {}).items():
            delta = movement["delta"]
            if delta >= 2:
                out.append(_alert("high", f"{faction} gained {delta} control points",
                                  f"now holding {movement['to']}"))
            elif delta <= -2:
                out.append(_alert("info", f"{faction} lost {abs(delta)} control points",
                                  f"now holding {movement['to']}"))

        research = changes.get("research") or {}
        for tech in research.get("techs_finished") or []:
            out.append(_alert("good", f"Tech finished: {tech}"))
        for project in research.get("projects_finished") or []:
            out.append(_alert("good", f"Project finished: {project}"))

        objectives = changes.get("objectives") or {}
        for objective in objectives.get("newly_completed") or []:
            out.append(_alert("good", f"Objective complete: {objective}"))
        for objective in objectives.get("newly_unlocked") or []:
            out.append(_alert("info", f"New objective: {objective}"))

        aliens = changes.get("aliens") or {}
        for site in aliens.get("new_sites") or []:
            out.append(_alert("high", f"Alien site detected: {site}",
                              "investigation windows do not stay open"))
        if (aliens.get("hate_delta") or 0) > 0:
            out.append(_alert("info", f"Alien hostility toward us rose "
                                      f"{_signed(aliens['hate_delta'])}"))

        for nation in changes.get("nations") or []:
            for note in nation["changes"]:
                if note in ("went to war",) or "nuclear programme" in note:
                    out.append(_alert("high", f"{nation['name']} {note}"))

        world = changes.get("world") or {}
        if world.get("nuclear_strikes"):
            out.append(_alert("high", "Nuclear weapons were used"))

    # Standing conditions — true of the board now, not of the change.
    if state:
        idle = [c["name"] for c in state.get("councilors") or []
                if not c.get("active_mission") and c.get("status") == "Active"]
        if idle:
            names = ", ".join(idle)
            out.append(_alert("high", f"{len(idle)} councilor{'s' if len(idle) > 1 else ''} idle: {names}",
                              "a mission phase that passes unassigned is a pure loss"))
        faction = state.get("faction") or {}
        if faction.get("unassigned_orgs"):
            out.append(_alert("info", f"{faction['unassigned_orgs']} orgs unassigned",
                              "orgs do nothing until a councilor carries them"))
        if not state.get("control_points"):
            out.append(_alert("info", "No control points held",
                              "nothing on Earth is yours yet"))

    out.sort(key=lambda item: LEVEL_ORDER.get(item["level"], 9))
    return out
