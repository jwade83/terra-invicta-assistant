"""Lookup over the game's own template data.

`StreamingAssets/Templates/` is 60 JSON files describing every tech, project,
org, module and weapon in the game, and the localization files carry the prose
that goes with them. Together they answer rules questions from the game's data
rather than from a model's recollection of it.
"""

import json
from functools import lru_cache
from pathlib import Path

# Template file -> the localization prefix its strings live under.
KINDS = {
    "tech": "TITechTemplate",
    "project": "TIProjectTemplate",
    "org": "TIOrgTemplate",
    "mission": "TIMissionTemplate",
    "trait": "TITraitTemplate",
    "councilor": "TICouncilorTypeTemplate",
    "habmodule": "TIHabModuleTemplate",
    "objective": "TIObjectiveTemplate",
    "effect": "TIEffectTemplate",
    "nation": "TINationTemplate",
    "faction": "TIFactionTemplate",
    "drive": "TIDriveTemplate",
    "event": "TINarrativeEventTemplate",
}
# Numeric or structural fields not worth returning verbatim.
NOISY = {"AI_techRole", "AI_criticalTech", "randomized", "allowedOnMarket",
         "factionAvailableChance", "initialUnlockChance", "deltaUnlockChance",
         "maxUnlockChance"}


class Reference:
    def __init__(self, templates_dir, names):
        self.dir = Path(templates_dir)
        self.names = names

    @lru_cache(maxsize=None)
    def _load(self, template):
        path = self.dir / f"{template}.json"
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        except ValueError:
            return {}
        records = data if isinstance(data, list) else list(data.values())
        return {r["dataName"]: r for r in records if isinstance(r, dict) and r.get("dataName")}

    def kinds(self):
        return sorted(KINDS)

    def search(self, query, kind=None, limit=10):
        """Case-insensitive match over data names and display names."""
        needle = query.lower().strip()
        if not needle:
            return []
        wanted = [KINDS[kind]] if kind in KINDS else list(KINDS.values())
        hits = []
        for template in wanted:
            for data_name in self._load(template):
                display = self.names.display(template, data_name) or data_name
                haystack = f"{data_name} {display}".lower()
                if needle in haystack:
                    exact = needle in (data_name.lower(), display.lower())
                    starts = display.lower().startswith(needle)
                    hits.append((0 if exact else (1 if starts else 2), display,
                                 {"kind": self._kind_of(template), "id": data_name,
                                  "name": display}))
        hits.sort(key=lambda item: (item[0], item[1]))
        return [entry for _, _, entry in hits[:limit]]

    def get(self, data_name, kind=None):
        """Full record: display strings plus the interesting template fields."""
        wanted = [KINDS[kind]] if kind in KINDS else list(KINDS.values())
        for template in wanted:
            record = self._load(template).get(data_name)
            if record is None:
                continue
            fields = {k: v for k, v in record.items()
                      if k not in NOISY and k != "dataName"
                      and v not in (None, "", [], {}, False)}
            return {
                "kind": self._kind_of(template),
                "id": data_name,
                "name": self.names.display(template, data_name) or data_name,
                "summary": self.names.get(template, "summary", data_name),
                "description": self.names.get(template, "description", data_name),
                "quote": self.names.get(template, "quote", data_name),
                "fields": fields,
            }
        return None

    @staticmethod
    def _kind_of(template):
        for kind, name in KINDS.items():
            if name == template:
                return kind
        return template
