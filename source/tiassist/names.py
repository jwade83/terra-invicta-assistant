"""Display names and flavour text from the game's own localization files.

Terra Invicta ships localization as flat `key=value` files, e.g.

    TITechTemplate.displayName.Accelerando=Accelerando
    TIProjectTemplate.summary.Project_TheirSignatures=We study the recovered samples...

Save files reference everything by template name, so this table is what turns
`Project_TheirSignatures` into "Alien Signatures".
"""

from pathlib import Path


class Names:
    def __init__(self, localization_dir):
        self.entries = {}
        directory = Path(localization_dir)
        if not directory.is_dir():
            return
        for path in sorted(directory.iterdir()):
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                key, sep, value = line.partition("=")
                if sep and key and "." in key:
                    self.entries[key.strip()] = value

    def get(self, kind, field, name, default=None):
        if not name:
            return default
        return self.entries.get(f"{kind}.{field}.{name}", default)

    def display(self, kind, name, default=None):
        """Human-readable name for a template, falling back to the raw name."""
        return self.get(kind, "displayName", name, default if default is not None else name)

    def summary(self, kind, name):
        return self.get(kind, "summary", name)

    # Convenience wrappers for the template types the digest actually uses.
    def tech(self, name):
        return self.display("TITechTemplate", name)

    def project(self, name):
        return self.display("TIProjectTemplate", name)

    def objective(self, name, faction=None):
        """Objective text is keyed per faction, e.g. `.TutorialSelectMission.ResistCouncil`."""
        if faction:
            found = self.get("TIObjectiveTemplate", "displayName", f"{name}.{faction}")
            if found:
                return found
        return self.display("TIObjectiveTemplate", name)

    def objective_solution(self, name, faction=None):
        if faction:
            found = self.get("TIObjectiveTemplate", "solution", f"{name}.{faction}")
            if found:
                return found
        return self.get("TIObjectiveTemplate", "solution", name)

    def mission(self, name):
        return self.display("TIMissionTemplate", name)

    def trait(self, name):
        return self.display("TITraitTemplate", name)

    def councilor_type(self, name):
        return self.display("TICouncilorTypeTemplate", name)
