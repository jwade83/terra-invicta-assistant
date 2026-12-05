"""Turn a raw Terra Invicta save into a compact, human-meaningful state.

The save is a dict of `gamestates`, keyed by fully-qualified C# type name. Each
entry is a {Key: {value: id}, Value: {...}} pair, and objects cross-reference
each other by that integer id. This module indexes those ids, then pulls out the
slice a player (or an assistant reading over their shoulder) actually cares
about.
"""

import re
from collections import Counter

COLOR_TAG = re.compile(r"</?(?:color|align|b|i|size|u)(?:=[^>]*)?>")
BR_TAG = re.compile(r"<br\s*/?>")

# Attributes the game shows on a councilor card, in the game's own order.
COUNCILOR_ATTRS = [
    "Persuasion", "Investigation", "Espionage", "Command",
    "Administration", "Science", "Security", "Loyalty",
]
RESOURCES = [
    "Money", "Influence", "Operations", "Boost", "MissionControl",
    "Research", "Projects", "Water", "Volatiles", "Metals",
    "NobleMetals", "Fissiles", "Antimatter", "Exotics",
]
NATION_STATS = [
    "GDP", "population", "unrest", "cohesion", "democracy", "education",
    "inequality", "sustainability", "militaryTechLevel", "economyScore",
]


def strip_tags(text):
    if not text:
        return ""
    text = BR_TAG.sub(" ", text)
    return COLOR_TAG.sub("", text).strip()


def fmt_date(date):
    if not date:
        return None
    return f"{date.get('year'):04d}-{date.get('month'):02d}-{date.get('day'):02d}"


def fmt_datetime(date):
    """Full timestamp — used to tell one campaign apart from another."""
    if not date:
        return None
    return (f"{date.get('year'):04d}-{date.get('month'):02d}-{date.get('day'):02d}"
            f"T{date.get('hour', 0):02d}:{date.get('minute', 0):02d}:{date.get('second', 0):02d}")


def nonzero(mapping, keys=None, precision=2):
    """Filter a numeric dict down to its meaningful entries."""
    out = {}
    for key, value in (mapping or {}).items():
        if keys and key not in keys:
            continue
        if isinstance(value, (int, float)) and abs(value) > 1e-6:
            out[key] = round(value, precision) if isinstance(value, float) else value
    return out


class Save:
    """Indexed view over a parsed save file."""

    def __init__(self, data):
        self.raw = data
        self.by_id = {}
        self.by_type = {}
        for type_name, entries in data.get("gamestates", {}).items():
            short = type_name.rsplit(".", 1)[-1]
            bucket = self.by_type.setdefault(short, [])
            for entry in entries:
                value = entry.get("Value")
                if not isinstance(value, dict):
                    continue
                identifier = entry.get("Key", {}).get("value")
                value["_id"] = identifier
                value["_type"] = short
                self.by_id[identifier] = value
                bucket.append(value)

    def all(self, type_name):
        return self.by_type.get(type_name, [])

    def one(self, type_name):
        items = self.all(type_name)
        return items[0] if items else None

    def deref(self, ref):
        """Resolve a {"value": id} reference (or a bare id) to its object."""
        if ref is None:
            return None
        if isinstance(ref, dict):
            ref = ref.get("value")
        return self.by_id.get(ref)

    def deref_all(self, refs):
        return [obj for obj in (self.deref(r) for r in (refs or [])) if obj]

    def name_of(self, ref):
        obj = self.deref(ref)
        if not obj:
            return None
        return obj.get("displayName") or obj.get("templateName")


def _region_nation(save, region):
    """Region -> owning nation object."""
    if not region:
        return None
    return save.deref(region.get("nation"))


def _councilor(save, names, obj):
    location = save.deref(obj.get("location"))
    nation = _region_nation(save, location) if location and location.get("_type") == "TIRegionState" else None
    orgs = [o.get("displayName") for o in save.deref_all(obj.get("orgs"))]

    mission = save.deref(obj.get("activeMission"))
    active = None
    if mission:
        active = {
            "mission": mission.get("displayName") or names.mission(mission.get("templateName")),
            "target": save.name_of(mission.get("target")),
            "resources": mission.get("resources"),
        }

    return {
        "name": obj.get("displayName"),
        "type": names.councilor_type(obj.get("typeTemplateName")),
        "attributes": nonzero(obj.get("attributes"), COUNCILOR_ATTRS),
        "traits": [names.trait(t) for t in obj.get("traitTemplateNames") or []],
        "orgs": orgs,
        "location": location.get("displayName") if location else None,
        "nation": nation.get("displayName") if nation else None,
        "status": obj.get("status"),
        "xp": obj.get("XP"),
        "active_mission": active,
        "last_mission": names.mission(obj.get("priorMissionTemplateName")) if obj.get("priorMissionTemplateName") else None,
        "repeat_order": obj.get("repeatOrder"),
    }


def _control_point(save, obj):
    nation = save.deref(obj.get("nation"))
    return {
        "nation": nation.get("displayName") if nation else None,
        "seat": obj.get("controlPointType"),
        "label": obj.get("displayName"),
        "defended": obj.get("defended"),
        "priorities": nonzero(obj.get("controlPointPriorities")),
    }


def _nation(save, obj):
    stats = {}
    for key in NATION_STATS:
        value = obj.get(key)
        if isinstance(value, (int, float)):
            stats[key] = round(value, 3)
    history = obj.get("historyPopulation") or []
    if history:
        stats["population"] = round(history[-1], 2)
    if obj.get("GDP"):
        stats["GDP"] = round(obj["GDP"] / 1e9, 1)  # billions
    holders = Counter()
    for point in save.deref_all(obj.get("controlPoints")):
        holder = save.deref(point.get("faction"))
        holders[holder.get("displayName") if holder else "unclaimed"] += 1
    return {
        "name": obj.get("displayName"),
        "stats": stats,
        "control_points": obj.get("numControlPoints"),
        "control_point_holders": dict(holders),
        "space_program": obj.get("spaceFlightProgram"),
        "nuclear_program": obj.get("nuclearProgram"),
        "nukes": obj.get("numNuclearWeapons"),
        "at_war": bool(obj.get("wars")),
        "allies": [save.name_of(r) for r in obj.get("allies") or []],
        "rivals": [save.name_of(r) for r in obj.get("rivals") or []],
        "investment_points_month": round(obj.get("baseInvestmentPoints_month") or 0, 2),
    }


def _research(save, names, faction):
    globals_ = save.one("TIGlobalResearchState") or {}
    finished = globals_.get("finishedTechsNames") or []
    progress = []
    for entry in globals_.get("techProgress") or []:
        contribution = 0.0
        for item in entry.get("factionContributions") or []:
            if item.get("Key", {}).get("value") == faction.get("_id"):
                contribution = item.get("Value") or 0.0
        progress.append({
            "tech": names.tech(entry.get("techTemplateName")),
            "accumulated": round(entry.get("accumulatedResearch") or 0, 1),
            "our_contribution": round(contribution, 1),
        })
    progress.sort(key=lambda item: -item["accumulated"])

    projects = []
    for entry in faction.get("currentProjectProgress") or []:
        projects.append({
            "project": names.project(entry.get("projectTemplateName")),
            "accumulated": round(entry.get("accumulatedResearch") or 0, 1),
            "slot": entry.get("slot"),
            "completed": entry.get("completed"),
        })

    return {
        "finished_techs": [names.tech(t) for t in finished],
        "techs_in_progress": progress[:8],
        "active_projects": projects,
        "available_projects": [names.project(p) for p in faction.get("availableProjectNames") or []],
        "finished_projects_count": len(faction.get("finishedProjectNames") or []),
        "recent_projects": [names.project(p) for p in (faction.get("finishedProjectNames") or [])[-6:]],
        "research_weights": faction.get("researchWeights"),
    }


def _log(save, limit):
    queue = save.one("TINotificationQueueState") or {}
    events = []
    for item in (queue.get("notificationSummaryQueue") or [])[:limit]:
        summary = strip_tags(item.get("itemSummary"))
        if summary:
            events.append(summary)
    return events


def extract(save, names, log_lines=25):
    """Produce the compact state dict used for display and for the model."""
    time_state = save.one("TITimeState") or {}
    globals_state = save.one("TIGlobalValuesState") or {}

    player = next((p for p in save.all("TIPlayerState") if not p.get("isAI")), None)
    faction = save.deref(player.get("faction")) if player else None
    if faction is None:
        raise ValueError("no human player faction found in save")

    # Control points per faction, for a quick read on who is winning Earth.
    standings = Counter()
    for point in save.all("TIControlPoint"):
        holder = save.deref(point.get("faction"))
        if holder:
            standings[holder.get("displayName")] += 1

    hate = {}
    for entry in faction.get("factionHate") or []:
        other = save.deref(entry.get("Key"))
        if other and entry.get("Value"):
            hate[other.get("displayName")] = round(entry["Value"], 1)

    councilors = [_councilor(save, names, c) for c in save.deref_all(faction.get("councilors"))]
    control_points = [_control_point(save, p) for p in save.deref_all(faction.get("controlPoints"))]

    # Nations worth reporting: ones we hold a seat in, or have a councilor in.
    nation_ids = set()
    for point in save.deref_all(faction.get("controlPoints")):
        nation = save.deref(point.get("nation"))
        if nation:
            nation_ids.add(nation["_id"])
    for councilor in save.deref_all(faction.get("councilors")):
        location = save.deref(councilor.get("location"))
        nation = _region_nation(save, location) if location and location.get("_type") == "TIRegionState" else None
        if nation:
            nation_ids.add(nation["_id"])
    nations = [_nation(save, save.by_id[i]) for i in sorted(nation_ids)]

    objectives = faction.get("objectiveNames") or {}
    ideology = faction.get("templateName")
    alien_sites = []
    for entry in faction.get("knownAlienSites") or []:
        region = save.deref(entry.get("Key"))
        if region:
            nation = _region_nation(save, region)
            alien_sites.append({
                "region": region.get("displayName"),
                "nation": nation.get("displayName") if nation else None,
                "detected": fmt_date(entry.get("Value")),
            })

    notifications = save.one("TINotificationQueueState") or {}

    return {
        "date": fmt_date(time_state.get("currentDateTime")),
        "campaign_started": fmt_datetime(globals_state.get("realWorldCampaignStart")),
        "days_in_campaign": time_state.get("daysInCampaign"),
        "scenario": time_state.get("masterMetaTemplateName"),
        "difficulty": globals_state.get("difficulty"),
        "game_version": globals_state.get("latestSaveVersion"),
        "tutorial_mode": globals_state.get("tutorialMode"),
        "faction": {
            "name": faction.get("displayName"),
            "ideology": faction.get("templateName"),
            "resources": nonzero(faction.get("resources"), RESOURCES),
            "income_year": nonzero(faction.get("baseIncomes_year"), RESOURCES),
            "mission_control_used": faction.get("missionControlUsage"),
            "available_orgs": len(faction.get("availableOrgs") or []),
            "available_councilors": len(faction.get("availableCouncilors") or []),
            "unassigned_orgs": len(faction.get("unassignedOrgs") or []),
            "fleets": len(faction.get("fleets") or []),
            "habs": len(faction.get("habSectors") or []),
            "atrocities": faction.get("atrocities"),
        },
        "councilors": councilors,
        "control_points": control_points,
        "nations": nations,
        "research": _research(save, names, faction),
        "objectives": {
            "unlocked": [
                {
                    "name": names.objective(k, ideology),
                    "tutorial": k.startswith("Tutorial"),
                    "how": strip_tags(names.objective_solution(k, ideology) or ""),
                }
                for k, v in objectives.items() if v == "Unlocked"
            ],
            "completed": [names.objective(k, ideology) for k, v in objectives.items()
                          if v == "Completed"],
        },
        "earth_standings": dict(standings.most_common()),
        "faction_hate_toward_us": hate,
        "aliens": {
            "known_sites": alien_sites,
            "alien_events_seen": notifications.get("alienEvents"),
            "alien_hate_of_us": faction.get("assessedAlienHateOfMe"),
            "abductions": faction.get("abductions"),
            "investigations": faction.get("alienInvestigations"),
        },
        "world": {
            "co2_ppm": round(globals_state.get("earthAtmosphericCO2_ppm") or 0, 1),
            "sea_level_cm": round(globals_state.get("globalSeaLevelAnomaly_cm") or 0, 1),
            "best_human_miltech": round(globals_state.get("bestGlobalHumanMiltech") or 0, 2),
            "nuclear_strikes": globals_state.get("nuclearStrikes"),
            "loose_nukes": globals_state.get("looseNukes"),
        },
        "recent_events": _log(save, log_lines),
    }
