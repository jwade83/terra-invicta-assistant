using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using Newtonsoft.Json.Linq;
using PavonisInteractive.TerraInvicta;
using PavonisInteractive.TerraInvicta.Actions;
using PavonisInteractive.TerraInvicta.Tasks;

namespace TIAssistBridge
{
    /// Phase 2–4 write routes. Every mutation goes through the game's own
    /// PlayerAction classes via faction.playerControl.StartAction, i.e. the
    /// exact path the interface's buttons take. Main thread only.
    ///
    /// The bridge does not stage or ask; approval lives in tiassist. This
    /// listener is loopback-only and tiassist is its only client.
    static class Writes
    {
        public static object Handle(string path, HttpListenerRequest req)
        {
            var j = Body(req);
            switch (path)
            {
                case "/research":             return Research();
                case "/research/priority":    return SetResearch(Int(j, req, "slot"), Int(j, req, "value"));
                case "/research/full":        return ResearchFull();
                case "/research/selectable":  return ResearchSelectable(Raw(j, req, "slot"));
                case "/research/project":     return SetProject(Int(j, req, "slot"), Str(j, req, "project"));
                case "/presets":              return Presets();
                case "/nation/controlpoints": return ControlPoints(Str(j, req, "nation"));
                case "/nation/preset":        return ApplyPreset(Str(j, req, "nation"), Int(j, req, "controlPoint"), Str(j, req, "preset"));
                case "/nation/priorities":    return SetPriorities(Str(j, req, "nation"), Int(j, req, "controlPoint"), j["priorities"] as JObject);
                case "/nation/abandon":       return Abandon(Str(j, req, "nation"), Bool(j, req, "autoRenew", false));
                case "/space/probe":          return LaunchProbe(Str(j, req, "body"));
                case "/councilor/augments":   return Augments(Str(j, req, "councilor"));
                case "/councilor/augment":    return Augment(Str(j, req, "councilor"), Raw(j, req, "stat"), Raw(j, req, "trait"));
                case "/recruits":             return Recruits();
                case "/recruit":              return Recruit(Str(j, req, "councilor"));
                case "/orgs/check":           return OrgCheck(Str(j, req, "org"), Raw(j, req, "councilor"));
                case "/orgs/buy":             return OrgBuy(Str(j, req, "org"), Raw(j, req, "councilor"));
                case "/orgs/sell":            return OrgSell(Str(j, req, "org"), Raw(j, req, "councilor"));
                case "/nation/invest/check":  return InvestCheck(Str(j, req, "nation"), Raw(j, req, "priority"));
                case "/nation/invest":        return Invest(Str(j, req, "nation"), Str(j, req, "priority"), Flt(j, req, "ips", 1f));
                case "/nation/diplomacy":     return Diplomacy(Str(j, req, "nation"));
                case "/nation/relation":      return Relation(Str(j, req, "nation"), Str(j, req, "target"), Str(j, req, "change"));
                case "/continue":             return Continue();
                case "/save":                 return QuickSave();
                case "/mission/assign":       return Assign(Str(j, req, "councilor"), Str(j, req, "mission"), Str(j, req, "target"), Flt(j, req, "spend", 0f));
                case "/mission/clear":        return Clear(Str(j, req, "councilor"));
                case "/mission/confirm":      return Confirm();
                case "/councilor/defensemode": return DefenseMode(Str(j, req, "councilor"), Bool(j, req, "on"));
                case "/councilor/permanent":   return PermanentAssignment(Str(j, req, "councilor"), Bool(j, req, "on"));
                case "/hab/build/check":      return HabBuildCheck(Str(j, req, "hab"), Str(j, req, "module"), Bool(j, req, "upgrade", false));
                case "/hab/build":            return HabBuild(Str(j, req, "hab"), Str(j, req, "module"), Raw(j, req, "pay"), Bool(j, req, "upgrade", false));
                default: throw new RouteError(404, $"no route: {path}");
            }
        }

        // ---------- research (phase 2) ----------

        const int SlotCount = 6; // 0–2 global techs, 3–5 faction projects

        static object Research()
        {
            var f = Router.RequirePlayer();
            var slots = new List<object>();
            for (int s = 0; s < SlotCount; s++)
            {
                string project = null; int weight = -1;
                try { weight = f.GetResearchPriority(s); } catch { }
                try { project = f.GetProjectInSlot(s)?.dataName; } catch { }
                bool unlocked = s < 3 || SlotUnlocked(f, s);
                slots.Add(new { slot = s, kind = SlotKind(s), unlocked, lockedBy = unlocked ? null : SlotUnlockHint(s), project, weight });
            }
            return new { faction = Router.Name(f), slots };
        }

        /// Full research picture: named techs in the global slots with progress,
        /// our contribution and the leader; our projects with progress and ETA;
        /// every tech and project we could pick right now, with cost and category.
        static object ResearchFull()
        {
            var f = Router.RequirePlayer();
            var grs = GameStateManager.GlobalResearch();
            var techSlots = new List<object>();
            for (int s = 0; s < 3; s++)
            {
                string name = null, cat = null; float acc = 0, cost = 0, ours = 0, frac = 0; string leader = null, eta = null;
                try
                {
                    var tp = grs.GetTechProgress(s);
                    if (tp != null)
                    {
                        name = tp.techTemplateName; acc = tp.accumulatedResearch; frac = tp.progressFrac;
                        var t = tp.techTemplate; if (t != null) { cost = t.researchCost; cat = t.techCategory.ToString(); }
                        if (tp.factionContributions != null && tp.factionContributions.TryGetValue(f, out var c)) ours = c;
                        try { var l = grs.Leader(s); leader = l != null ? Router.Name(l) : null; } catch { }
                    }
                }
                catch { }
                try { eta = grs.TechCompletionDate(s); } catch { }
                int w = -1; try { w = f.GetResearchPriority(s); } catch { }
                techSlots.Add(new { slot = s, tech = name, category = cat, cost, accumulated = acc, ours, progress = frac, leader, eta, weight = w });
            }
            var projectSlots = new List<object>();
            // Slots 3, 4, 5 are the HQ project, the org-granted project and the
            // hab-granted project. 4 and 5 exist only once unlocked (an org with
            // project capacity; an active hab module with incomeProjects > 0).
            for (int s = 3; s < 6; s++)
            {
                bool unlocked = SlotUnlocked(f, s);
                if (!unlocked)
                {
                    projectSlots.Add(new { slot = s, kind = SlotKind(s), unlocked = false, lockedBy = SlotUnlockHint(s), project = (string)null, weight = 0 });
                    continue;
                }
                string name = null, cat = null; float acc = 0, cost = 0; bool done = false; string eta = null; int w = -1;
                try { var pt = f.GetProjectInSlot(s); if (pt != null) { name = pt.dataName; cost = SafeCost(pt, f); cat = pt.techCategory.ToString(); } } catch { }
                try { var pp = f.GetProjectProgressInSlot(s); if (pp != null) { acc = pp.accumulatedResearch; done = pp.completed; if (name == null) name = pp.projectTemplateName; } } catch { }
                try { eta = f.ProjectCompletionDate(s); } catch { }
                try { w = f.GetResearchPriority(s); } catch { }
                projectSlots.Add(new { slot = s, kind = SlotKind(s), unlocked = true, lockedBy = (string)null, project = name, category = cat, cost, accumulated = acc, completed = done, eta, weight = w });
            }
            var availableTechs = new List<object>();
            try
            {
                foreach (var t in TIGlobalResearchState.AvailableTechs())
                    availableTechs.Add(new { tech = t.dataName, category = t.techCategory.ToString(), cost = t.researchCost, prereqs = t.prereqs });
            }
            catch { }
            var availableProjects = new List<object>();
            try
            {
                foreach (var pr in f.availableProjects ?? new List<TIProjectTemplate>())
                    availableProjects.Add(new { project = pr.dataName, category = pr.techCategory.ToString(), cost = SafeCost(pr, f), repeatable = SafeBoolP(() => pr.repeatable), prereqs = pr.prereqs, effects = pr.effects });
            }
            catch { }
            List<string> finished = new List<string>(); try { finished = grs.finishedTechsNames.ToList(); } catch { }
            float income = 0; try { income = f.GetMonthlyIncome(FactionResource.Research); } catch { }
            return new { faction = Router.Name(f), researchPerMonth = income, techSlots, projectSlots, availableTechs, availableProjects, finishedTechs = finished };
        }

        // ---------- project selection ----------
        //
        // The Select Project button starts SelectProjectForDevelopmentAction(
        // faction, slot, template) -> TIFactionState.SetProjectInSlot. The
        // picker's list is TIFactionState.SelectableProjects(slot): every
        // available project except those already in a slot.

        // Repeatable projects cost researchCost x (1 + times completed), scaled by
        // the campaign research speed: TIProjectTemplate.GetResearchCost(faction).
        static float SafeCost(TIProjectTemplate t, TIFactionState f) { try { return t.GetResearchCost(f); } catch { return t.researchCost; } }
        static bool SafeBoolP(Func<bool> g) { try { return g(); } catch { return false; } }

        static string ProjectDisplay(TIProjectTemplate t)
        {
            try { var d = t.displayName; if (!string.IsNullOrEmpty(d)) return d; } catch { }
            return t.dataName;
        }

        static TIProjectTemplate FindSelectableProject(TIFactionState f, int slot, string key)
        {
            var list = f.SelectableProjects(slot);
            var hits = list.Where(t => string.Equals(t.dataName, key, StringComparison.OrdinalIgnoreCase)
                                    || string.Equals("Project_" + key, t.dataName, StringComparison.OrdinalIgnoreCase)
                                    || string.Equals(ProjectDisplay(t), key, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hits.Count == 0) hits = list.Where(t => Router.Match(t.dataName, key) || Router.Match(ProjectDisplay(t), key)).ToList();
            if (hits.Count == 1) return hits[0];
            if (hits.Count == 0) throw new RouteError(404, $"no selectable project matches '{key}' for slot {slot}; selectable: {string.Join(", ", list.Select(ProjectDisplay))}");
            throw new RouteError(409, $"ambiguous project '{key}': {string.Join(", ", hits.Select(ProjectDisplay))}");
        }

        static object ResearchSelectable(string slotText)
        {
            var f = Router.RequirePlayer();
            int slot = -1; int.TryParse(slotText ?? "", out slot);
            if (slot >= 0 && !SlotUnlocked(f, slot)) throw new RouteError(409, $"slot {slot} is locked: needs {SlotUnlockHint(slot)}");
            var list = f.SelectableProjects(slot);
            var rows = list.Select(t => new { project = t.dataName, name = ProjectDisplay(t), category = t.techCategory.ToString(), cost = SafeCost(t, f) }).OrderBy(r => r.category).ThenBy(r => r.cost).ToList();
            var slots = new List<object>();
            for (int s = 3; s < 6; s++)
            {
                bool ok = SlotUnlocked(f, s);
                string cur = null; bool done = false;
                try { cur = f.GetProjectInSlot(s)?.dataName; } catch { }
                try { done = f.ResearchProjectCompleted(s); } catch { }
                slots.Add(new { slot = s, kind = SlotKind(s), unlocked = ok, project = cur, completed = done, needsNewProject = ok && (cur == null || done) });
            }
            return new { faction = Router.Name(f), forSlot = slot, slots, selectable = rows, count = rows.Count };
        }

        static object SetProject(int slot, string project)
        {
            if (slot < 3 || slot > 5) throw new RouteError(400, "slot must be 3, 4 or 5 (HQ, org-granted, hab-granted project slot)");
            var f = Router.RequirePlayer();
            if (!SlotUnlocked(f, slot)) throw new RouteError(409, $"slot {slot} is locked: needs {SlotUnlockHint(slot)}");
            var t = FindSelectableProject(f, slot, project);
            string before = null; try { before = f.GetProjectInSlot(slot)?.dataName; } catch { }
            f.playerControl.StartAction(new SelectProjectForDevelopmentAction(f, slot, t));
            string after = null; try { after = f.GetProjectInSlot(slot)?.dataName; } catch { }
            return new { slot, before, after, project = t.dataName, name = ProjectDisplay(t), cost = SafeCost(t, f), applied = after == t.dataName, display = after == t.dataName ? $"{ProjectDisplay(t)} now in slot {slot}" : "did not take", research = Research() };
        }

        static string SlotKind(int s) => s < 3 ? "tech" : s == 3 ? "project (HQ)" : s == 4 ? "project (org-granted)" : "project (hab-granted)";

        static bool SlotUnlocked(TIFactionState f, int s)
        {
            if (s < 3) return true;
            try { return f.ProjectAllowedInSlot(s); } catch { }
            try { return s == 3 || (s == 4 && f.OrgProjectAllowed()) || (s == 5 && f.HabProjectAllowed()); } catch { return s == 3; }
        }

        static string SlotUnlockHint(int s) => s == 4
            ? "an org that grants project capacity, held by an active councilor"
            : s == 5 ? "an active hab module that grants an engineering project (a lab)" : null;

        static object SetResearch(int slot, int value)
        {
            if (slot < 0 || slot >= SlotCount) throw new RouteError(400, $"slot must be 0–{SlotCount - 1}");
            if (value < 0 || value > 3) throw new RouteError(400, "value must be 0–3");
            var f = Router.RequirePlayer();
            if (!SlotUnlocked(f, slot)) throw new RouteError(409, $"slot {slot} is locked: needs {SlotUnlockHint(slot)}");
            int before = f.GetResearchPriority(slot);
            f.playerControl.StartAction(new SetResearchPriorityAction(f, slot, value));
            return new { slot, before, after = f.GetResearchPriority(slot), research = Research() };
        }

        // ---------- nation priorities (phase 3) ----------

        static object Presets()
        {
            var all = TemplateManager.GetAllTemplates<TIPriorityPresetTemplate>();
            return all.Select(p => new { preset = p.dataName }).ToList();
        }

        static TINationState FindNation(string key)
        {
            var nations = GameStateManager.AllNations();
            var hits = nations.Where(n => Router.Id(n) == key || string.Equals(Router.Name(n), key, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hits.Count == 0) hits = nations.Where(n => Router.Match(Router.Name(n), key)).ToList();
            if (hits.Count == 1) return hits[0];
            if (hits.Count == 0) throw new RouteError(404, $"no nation matches '{key}'");
            throw new RouteError(409, $"ambiguous nation '{key}': {string.Join(", ", hits.Take(10).Select(Router.Name))}");
        }

        static object CpInfo(TIControlPoint cp, TIFactionState me) => new
        {
            index = cp.positionInNation,
            type = cp.controlPointTypeDisplayName,
            owner = cp.faction != null ? Router.Name(cp.faction) : null,
            ours = cp.faction != null && cp.faction == me,
            executive = cp.executive,
            priorities = Priorities(cp),
        };

        static Dictionary<string, int> Priorities(TIControlPoint cp)
        {
            var d = new Dictionary<string, int>();
            foreach (var pt in Enums.PriorityTypes)
            {
                try { d[pt.ToString()] = cp.GetControlPointPriority(pt, false); } catch { d[pt.ToString()] = -1; }
            }
            return d;
        }

        static object SetPriorities(string nation, int index, JObject priorities)
        {
            if (priorities == null || !priorities.HasValues) throw new RouteError(400, "priorities object required, e.g. {\"Economy\": 2}");
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            var cp = n.GetControlPoint(index) ?? throw new RouteError(404, $"{Router.Name(n)} has no control point {index}");
            if (cp.faction != f) throw new RouteError(403, $"control point {index} of {Router.Name(n)} is not ours");
            var parsed = new List<KeyValuePair<PriorityType, int>>();
            foreach (var prop in priorities.Properties())
            {
                if (!Enum.TryParse<PriorityType>(prop.Name, true, out var pt)) throw new RouteError(400, $"unknown priority '{prop.Name}'");
                int v = prop.Value.Type == JTokenType.Integer ? (int)prop.Value : int.TryParse(prop.Value.ToString(), out var vv) ? vv : throw new RouteError(400, $"{prop.Name} must be an integer");
                if (v < 0 || v > 3) throw new RouteError(400, $"{prop.Name} must be 0–3");
                parsed.Add(new KeyValuePair<PriorityType, int>(pt, v));
            }
            var before = Priorities(cp);
            // Bulk-set like ApplyInvestmentTemplateToControlPoint does, then one
            // normal call so the game recomputes.
            for (int i = 0; i < parsed.Count; i++)
                cp.SetControlPointPriority(parsed[i].Key, parsed[i].Value, skipUpdate: true, bulkUpdate: true);
            var last = parsed[parsed.Count - 1];
            cp.SetControlPointPriority(last.Key, last.Value);
            return new { nation = Router.Name(n), controlPoint = CpInfo(cp, f), before, applied = true };
        }

        // Abandon Nation: the button on the nation panel. All our control points
        // in the nation get the crackdown-equivalent state (no benefits, easier to
        // purge, zero cost against the control point cap) for the abandon period.
        // autoRenew mirrors the "Auto-Renew Abandon" checkbox.
        static object Abandon(string nation, bool autoRenew)
        {
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            var ours = n.controlPoints.Where(cp => cp.faction == f).ToList();
            if (ours.Count == 0) throw new RouteError(403, $"we hold no control points in {Router.Name(n)}");
            var before = ours.Select(cp => new { index = cp.positionInNation, disabled = cp.benefitsDisabled }).ToList();
            f.playerControl.StartAction(new SelfDisableControlPoints(f, n));
            if (autoRenew) f.playerControl.StartAction(new SetNationAutoAbandon(f, n, true));
            var after = n.controlPoints.Where(cp => cp.faction == f).Select(cp => new { index = cp.positionInNation, disabled = cp.benefitsDisabled }).ToList();
            return new { nation = Router.Name(n), abandoned = true, autoRenew, before, after };
        }

        // ---------- probe launch ----------
        //
        // The body's "Launch Prospector Probe" operation: LaunchProbeOperation,
        // confirmed with ConfirmOperationAction(faction, body, op, cost) using
        // the cheapest-fastest of ResourceCostOptions (Earth launch, or a
        // shipyard hab if we had one). OnOperationConfirm calls
        // LaunchProspector, logs it, and completes the tutorial milestone.

        static object LaunchProbe(string bodyName)
        {
            var f = Router.RequirePlayer();
            var body = GameStateManager.IterateByClass<TISpaceBodyState>().FirstOrDefault(b => string.Equals(Router.Name(b), bodyName, StringComparison.OrdinalIgnoreCase))
                       ?? throw new RouteError(404, $"no space body '{bodyName}'");
            if (f.Prospected(body)) throw new RouteError(409, $"{Router.Name(body)} is already prospected");
            if (f.ProspectorEnRoute(body)) throw new RouteError(409, $"a probe to {Router.Name(body)} is already en route");
            var op = OperationsManager.operationsLookup[typeof(LaunchProbeOperation)] as LaunchProbeOperation
                     ?? throw new RouteError(500, "probe operation not registered");
            if (!op.OpVisibleToActor(f, body)) throw new RouteError(409, $"the game does not offer a probe to {Router.Name(body)} (no hab sites, alien territory, or not explorable)");
            var options = op.ResourceCostOptions(f, body, f, checkCanAfford: true);
            if (options.Count == 0) throw new RouteError(409, $"cannot afford a probe to {Router.Name(body)}: {Newtonsoft.Json.JsonConvert.SerializeObject(PriceRows(op.EarthCost(f, body)))}");
            var cost = options[0];
            var before = Router.ResourcesOf(f);
            f.playerControl.StartAction(new ConfirmOperationAction(f, body, op, cost));
            bool enRoute = false; try { enRoute = f.ProspectorEnRoute(body); } catch { }
            string arrival = null; try { var a = f.ProspectorArrival(body); arrival = a?.ToString(); } catch { }
            return new { body = Router.Name(body), launched = enRoute, cost = PriceRows(cost), days = cost.completionTime_days, arrival, display = enRoute ? $"probe launched to {Router.Name(body)}, survey in {cost.completionTime_days:0} days" : "launch did not take", resourcesBefore = before, resourcesAfter = Router.ResourcesOf(f) };
        }

        // ---------- councilor augmentation (XP) ----------
        //
        // The augment screen lists TICouncilorState.GetCandidateAugmentations():
        // +1 to an attribute (flat XP) or a trait gain/upgrade/removal (XP plus
        // any Money/Influence/Ops/Boost on the trait). Applying is
        // AugmentCouncilorAction -> ApplyAugmentation, the screen's button.

        static string TraitName(TITraitTemplate t) { try { return t.displayName ?? t.dataName; } catch { return t?.dataName; } }

        static object AugRow(CouncilorAugmentationOption o, TICouncilorState c)
        {
            string kind = o.stat != CouncilorAttribute.None ? "attribute" : (o.traitToGain != null ? (o.traitToLose != null ? "trait-upgrade" : "trait-gain") : "trait-remove");
            var cost = new List<object>();
            try { foreach (var rv in o.resourceCost?.resourceCosts ?? new List<ResourceValue>()) if (rv.value != 0) cost.Add(new { resource = rv.resource.ToString(), amount = rv.value }); } catch { }
            string summary = null; try { summary = Plain(o.traitToGain?.fullTraitSummary ?? o.traitToLose?.fullTraitSummary); } catch { }
            return new
            {
                kind,
                stat = o.stat != CouncilorAttribute.None ? o.stat.ToString() : null,
                current = o.stat != CouncilorAttribute.None ? (int?)c.GetAttribute(o.stat, includeOrgs: false) : null,
                traitGain = o.traitToGain?.dataName, traitGainName = o.traitToGain != null ? TraitName(o.traitToGain) : null,
                traitLose = o.traitToLose?.dataName, traitLoseName = o.traitToLose != null ? TraitName(o.traitToLose) : null,
                xpCost = o.XPCost, resourceCost = cost,
                affordable = o.CouncilorCanAfford(c),
                summary,
            };
        }

        static object Augments(string councilor)
        {
            var f = Router.RequirePlayer();
            var c = Router.FindCouncilor(councilor);
            var opts = c.GetCandidateAugmentations();
            return new
            {
                councilor = Router.Name(c), xp = c.XP,
                attributes = c.attributes.ToDictionary(kv => kv.Key.ToString(), kv => kv.Value),
                traits = c.traits.Select(t => TraitName(t)).ToList(),
                capContribution = c.controlPointCapacity,
                options = opts.Select(o => AugRow(o, c)).ToList(),
            };
        }

        static object Augment(string councilor, string stat, string trait)
        {
            var f = Router.RequirePlayer();
            var c = Router.FindCouncilor(councilor);
            if (string.IsNullOrEmpty(stat) == string.IsNullOrEmpty(trait)) throw new RouteError(400, "give exactly one of stat (e.g. Administration) or trait (name or id)");
            var opts = c.GetCandidateAugmentations();
            CouncilorAugmentationOption? pick = null;
            if (!string.IsNullOrEmpty(stat))
            {
                if (!Enum.TryParse<CouncilorAttribute>(stat, true, out var attr)) throw new RouteError(400, $"unknown attribute '{stat}'");
                foreach (var o in opts) if (o.stat == attr) { pick = o; break; }
                if (pick == null) throw new RouteError(409, $"{Router.Name(c)} cannot raise {attr} (at cap or not offered)");
            }
            else
            {
                var hits = opts.Where(o => o.traitToGain != null && (string.Equals(o.traitToGain.dataName, trait, StringComparison.OrdinalIgnoreCase) || string.Equals(TraitName(o.traitToGain), trait, StringComparison.OrdinalIgnoreCase))).ToList();
                if (hits.Count == 0) hits = opts.Where(o => o.traitToGain != null && (Router.Match(o.traitToGain.dataName, trait) || Router.Match(TraitName(o.traitToGain), trait))).ToList();
                if (hits.Count == 0) hits = opts.Where(o => o.traitToGain == null && o.traitToLose != null && (Router.Match(o.traitToLose.dataName, trait) || Router.Match(TraitName(o.traitToLose), trait))).ToList();
                if (hits.Count == 0) throw new RouteError(404, $"no augmentation matching '{trait}' offered to {Router.Name(c)}");
                if (hits.Count > 1) throw new RouteError(409, $"ambiguous trait '{trait}': {string.Join(", ", hits.Select(h => TraitName(h.traitToGain ?? h.traitToLose)))}");
                pick = hits[0];
            }
            var o2 = pick.Value;
            if (!o2.CouncilorCanAfford(c)) throw new RouteError(409, $"cannot afford: {Newtonsoft.Json.JsonConvert.SerializeObject(AugRow(o2, c))}");
            int xpBefore = c.XP; var capBefore = c.controlPointCapacity;
            var attrsBefore = c.attributes.ToDictionary(kv => kv.Key.ToString(), kv => kv.Value);
            f.playerControl.StartAction(new AugmentCouncilorAction(c, o2));
            return new
            {
                councilor = Router.Name(c), applied = AugRow(o2, c),
                xp = new { before = xpBefore, after = c.XP },
                capContribution = new { before = capBefore, after = c.controlPointCapacity },
                attributesBefore = attrsBefore, attributesAfter = c.attributes.ToDictionary(kv => kv.Key.ToString(), kv => kv.Value),
                traits = c.traits.Select(t => TraitName(t)).ToList(),
                display = o2.stat != CouncilorAttribute.None ? $"{Router.Name(c)} {o2.stat} {attrsBefore[o2.stat.ToString()]} -> {c.GetAttribute(o2.stat, includeOrgs: false)}" : $"{Router.Name(c)} gained {TraitName(o2.traitToGain ?? o2.traitToLose)}",
            };
        }

        // ---------- recruiting ----------
        //
        // The recruit screen lists TIFactionState.availableCouncilors; hiring is
        // RecruitCouncilorAction -> AddAvailableCouncilor (which pays
        // HireRecruitCost). Council size is maxCouncilSize (4 + Clandestine
        // Cells + Covert Operations, capped at 6).

        static object RecruitRow(TICouncilorState c, TIFactionState f)
        {
            var a = c.attributes.ToDictionary(kv => kv.Key.ToString(), kv => kv.Value);
            int cap = 0; try { cap = c.controlPointCapacity; } catch { }
            List<string> missions = new List<string>();
            try { missions = c.GetPossibleMissionList(filterForCouncilorConditions: false).Select(Router.MissionName).ToList(); } catch { }
            var cost = new List<object>(); bool affordable = false;
            try { var hc = c.HireRecruitCost(f); affordable = hc.CanAfford(f); foreach (var rv in hc.resourceCosts ?? new List<ResourceValue>()) cost.Add(new { resource = rv.resource.ToString(), amount = rv.value }); } catch { }
            return new
            {
                id = Router.Id(c), name = Router.Name(c), type = c.typeTemplateName,
                attributes = a, capContribution = cap,
                traits = c.traits.Select(TraitName).ToList(),
                missions, hasIncreaseUnrest = missions.Contains("Unrest"), hasCoup = missions.Contains("Coup"),
                hireCost = cost, affordable,
                home = c.homeRegion != null ? Router.Name(c.homeRegion) : null,
            };
        }

        static object Recruits()
        {
            var f = Router.RequirePlayer();
            var list = (f.availableCouncilors ?? new List<TICouncilorState>()).Select(c => RecruitRow(c, f)).ToList();
            return new { faction = Router.Name(f), councilSize = f.councilors.Count, maxCouncilSize = f.maxCouncilSize, emptySlots = f.emptyCouncilorSlots, candidates = list };
        }

        static object Recruit(string key)
        {
            var f = Router.RequirePlayer();
            if (f.emptyCouncilorSlots <= 0) throw new RouteError(409, $"council is full ({f.councilors.Count}/{f.maxCouncilSize}); Covert Operations raises the cap to 6");
            var pool = f.availableCouncilors ?? new List<TICouncilorState>();
            var hits = pool.Where(c => Router.Id(c) == key || string.Equals(Router.Name(c), key, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hits.Count == 0) hits = pool.Where(c => Router.Match(Router.Name(c), key)).ToList();
            if (hits.Count == 0) throw new RouteError(404, $"no recruit matches '{key}'; have: {string.Join(", ", pool.Select(Router.Name))}");
            if (hits.Count > 1) throw new RouteError(409, $"ambiguous recruit '{key}': {string.Join(", ", hits.Select(Router.Name))}");
            var c = hits[0];
            if (!c.HireRecruitCost(f).CanAfford(f)) throw new RouteError(409, "cannot afford the hire cost");
            var before = Router.ResourcesOf(f);
            f.playerControl.StartAction(new RecruitCouncilorAction(c, f));
            bool ok = f.councilors.Contains(c);
            return new { recruited = ok, councilor = Router.Name(c), councilSize = f.councilors.Count, maxCouncilSize = f.maxCouncilSize, display = ok ? $"{Router.Name(c)} joined the council" : "hire did not take", resourcesBefore = before, resourcesAfter = Router.ResourcesOf(f) };
        }

        // ---------- orgs: buy, sell ----------
        //
        // The org screen's buy button starts PurchaseOrgAction(org, faction,
        // councilor): TIFactionState.PurchaseOrg pays GetPurchaseCost (or the
        // transfer cost for an org already in our unassigned pool) and assigns
        // it. Councilor null means straight to the faction pool. Eligibility
        // and Administration capacity are the game's own checks.

        static TIOrgState FindOrg(TIFactionState f, string key, out bool inPool)
        {
            var market = f.availableOrgs ?? new List<TIOrgState>();
            var pool = f.unassignedOrgs ?? new List<TIOrgState>();
            var all = market.Select(o => (o, false)).Concat(pool.Select(o => (o, true))).ToList();
            var hits = all.Where(x => Router.Id(x.o) == key || string.Equals(Router.Name(x.o), key, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hits.Count == 0) hits = all.Where(x => Router.Match(Router.Name(x.o), key)).ToList();
            if (hits.Count == 1) { inPool = hits[0].Item2; return hits[0].o; }
            if (hits.Count == 0) throw new RouteError(404, $"no org on the market or in our pool matches '{key}'");
            throw new RouteError(409, $"ambiguous org '{key}': {string.Join(", ", hits.Select(x => Router.Name(x.o)))}");
        }

        static object CostRows(TIResourcesCost cost, TIFactionState f)
        {
            var rows = new List<object>();
            foreach (var rv in cost.resourceCosts ?? new List<ResourceValue>())
            {
                float have = 0f; try { have = f.GetCurrentResourceAmount(rv.resource); } catch { }
                rows.Add(new { resource = rv.resource.ToString(), amount = rv.value, onHand = have });
            }
            return rows;
        }

        static object OrgCheck(string org, string councilor)
        {
            var f = Router.RequirePlayer();
            var o = FindOrg(f, org, out bool inPool);
            var cost = inPool ? o.GetTransferCost() : o.GetPurchaseCost(f);
            bool affordable = false; try { affordable = cost.CanAfford(f); } catch { }
            object who = null;
            if (!string.IsNullOrEmpty(councilor))
            {
                var c = Router.FindCouncilor(councilor);
                bool eligible = o.IsEligibleForCouncilor(c);
                bool capacity = c.SufficientCapacityForOrg(o);
                who = new
                {
                    councilor = Router.Name(c),
                    administration = c.GetAttribute(CouncilorAttribute.Administration),
                    spareCapacity = c.SpareCapacityForOrgs(),
                    orgTier = o.tier,
                    eligible,
                    sufficientCapacity = capacity,
                    reason = eligible ? null : Plain(o.IneligibleReasonString(c)),
                };
            }
            return new
            {
                org = Router.OrgInfo(o), source = inPool ? "pool" : "market",
                cost = CostRows(cost, f), affordable, councilorCheck = who,
                ok = affordable && (who == null || ((bool)who.GetType().GetProperty("eligible").GetValue(who) && (bool)who.GetType().GetProperty("sufficientCapacity").GetValue(who))),
            };
        }

        static object OrgBuy(string org, string councilor)
        {
            var f = Router.RequirePlayer();
            var o = FindOrg(f, org, out bool inPool);
            TICouncilorState c = null;
            if (!string.IsNullOrEmpty(councilor))
            {
                c = Router.FindCouncilor(councilor);
                if (!o.IsEligibleForCouncilor(c)) throw new RouteError(409, $"{Router.Name(o)} is not eligible for {Router.Name(c)}: {Plain(o.IneligibleReasonString(c))}");
                if (!c.SufficientCapacityForOrg(o)) throw new RouteError(409, $"{Router.Name(c)} lacks Administration capacity for a tier {o.tier} org (spare {c.SpareCapacityForOrgs()})");
            }
            else if (inPool) throw new RouteError(400, "org is already in our pool; name a councilor to assign it to");
            if (!f.CanPurchaseOrg(o)) throw new RouteError(409, $"cannot afford {Router.Name(o)}: {Newtonsoft.Json.JsonConvert.SerializeObject(CostRows(inPool ? o.GetTransferCost() : o.GetPurchaseCost(f), f))}");
            var cost = CostRows(inPool ? o.GetTransferCost() : o.GetPurchaseCost(f), f);
            var before = Router.ResourcesOf(f);
            f.playerControl.StartAction(new PurchaseOrgAction(o, f, c));
            var holder = o.assignedCouncilor != null ? Router.Name(o.assignedCouncilor) : null;
            bool ok = c != null ? (o.assignedCouncilor == c) : (f.unassignedOrgs != null && f.unassignedOrgs.Contains(o));
            return new
            {
                purchased = ok, org = Router.Name(o), holder, toPool = c == null, cost,
                display = ok ? (c != null ? $"{Router.Name(o)} now held by {holder}" : $"{Router.Name(o)} added to the faction pool") : "purchase did not take",
                resourcesBefore = before, resourcesAfter = Router.ResourcesOf(f),
            };
        }

        static object OrgSell(string org, string councilor)
        {
            var f = Router.RequirePlayer();
            TIOrgState o = null; TICouncilorState c = null;
            if (!string.IsNullOrEmpty(councilor))
            {
                c = Router.FindCouncilor(councilor);
                var held = c.orgs ?? new List<TIOrgState>();
                var hits = held.Where(x => Router.Id(x) == org || string.Equals(Router.Name(x), org, StringComparison.OrdinalIgnoreCase)).ToList();
                if (hits.Count == 0) hits = held.Where(x => Router.Match(Router.Name(x), org)).ToList();
                if (hits.Count == 0) throw new RouteError(404, $"{Router.Name(c)} holds no org matching '{org}'; has: {string.Join(", ", held.Select(Router.Name))}");
                if (hits.Count > 1) throw new RouteError(409, $"ambiguous org '{org}': {string.Join(", ", hits.Select(Router.Name))}");
                o = hits[0];
                if (!c.CanRemoveOrg(o)) throw new RouteError(409, $"{Router.Name(o)} cannot be removed from {Router.Name(c)} right now (mission in progress or Administration would drop below what the remaining orgs need)");
            }
            else
            {
                var pool = f.unassignedOrgs ?? new List<TIOrgState>();
                var hits = pool.Where(x => Router.Id(x) == org || Router.Match(Router.Name(x), org)).ToList();
                if (hits.Count != 1) throw new RouteError(hits.Count == 0 ? 404 : 409, $"pool org '{org}': {hits.Count} matches");
                o = hits[0];
            }
            var price = CostRows(o.GetSalePrice(), f);
            var before = Router.ResourcesOf(f);
            f.playerControl.StartAction(new SellOrgAction(o, f, c));
            bool gone = (c == null || !(c.orgs ?? new List<TIOrgState>()).Contains(o)) && !(f.unassignedOrgs ?? new List<TIOrgState>()).Contains(o);
            return new { sold = gone, org = Router.Name(o), from = c != null ? Router.Name(c) : "pool", salePrice = price, display = gone ? $"{Router.Name(o)} sold" : "sale did not take", resourcesBefore = before, resourcesAfter = Router.ResourcesOf(f) };
        }

        // ---------- direct investment ----------
        //
        // The nation panel's Invest button runs DirectInvestAction(faction,
        // nation, priority, IPs): TINationState.DirectInvestment adds the points
        // and InvestmentPointDirectPurchasePrice(priority) x IPs is paid. The
        // nation accepts at most MaxAnnualDirectInvestIPs per year; eligibility
        // per priority is CanDirectInvest.


        // ---------- hab module construction ----------
        //
        // The hab screen's "build module" button is BuildHabModuleAction
        // (module template, sector, slot, cost) -> hab.InitiateModuleConstruction,
        // which pays the cost and starts the clock. Two prices, the two the
        // purchase popup shows: CostFromEarth (launched, so the transfer time is
        // in the completion time) and CostFromSpace with substituteBoost, which
        // spends the stockpile and covers any shortfall with Boost.
        //
        // Slot choice follows the game: hab.GetSlotForNewModule puts a core in
        // the core slot, a mine in the single mine slot (sector 0, slot 1 - so a
        // base can only ever have ONE mining complex), and everything else in
        // the first slot where IsModuleValidForSlot passes.

        static TIHabState FindHab(string name)
        {
            var f = Router.RequirePlayer();
            if (string.IsNullOrEmpty(name)) throw new RouteError(400, "hab is required");
            var ours = new List<TIHabState>();
            foreach (var h in GameStateManager.IterateByClass<TIHabState>())
            {
                TIFactionState owner = null;
                try { owner = h.ref_faction; } catch { }
                if (owner != f) { try { owner = h.coreFaction; } catch { } }
                if (owner == f) ours.Add(h);
            }
            var hit = ours.FirstOrDefault(h => string.Equals(Router.Name(h), name, StringComparison.OrdinalIgnoreCase))
                   ?? ours.FirstOrDefault(h => Router.Name(h).IndexOf(name, StringComparison.OrdinalIgnoreCase) >= 0);
            if (hit == null) throw new RouteError(404, $"no hab of ours matches '{name}' (have: {string.Join(", ", ours.Select(Router.Name))})");
            return hit;
        }

        static TIHabModuleTemplate FindModuleTemplate(string name)
        {
            if (string.IsNullOrEmpty(name)) throw new RouteError(400, "module is required");
            var t = TemplateManager.Find<TIHabModuleTemplate>(name);
            if (t != null) return t;
            var all = TemplateManager.HabModuleTemplates.ToList();
            t = all.FirstOrDefault(x => string.Equals(x.dataName, name, StringComparison.OrdinalIgnoreCase))
             ?? all.FirstOrDefault(x => string.Equals(ModuleName(x), name, StringComparison.OrdinalIgnoreCase))
             ?? all.FirstOrDefault(x => ModuleName(x).IndexOf(name, StringComparison.OrdinalIgnoreCase) >= 0);
            if (t == null) throw new RouteError(404, $"no hab module template matches '{name}'");
            return t;
        }

        static string ModuleName(TIHabModuleTemplate t)
        {
            try { return t.friendlyName ?? t.dataName; } catch { return t.dataName; }
        }

        static object CostRow(TIResourcesCost c, TIFactionState f)
        {
            if (c == null) return null;
            bool afford = false; try { afford = c.CanAfford(f); } catch { }
            float days = 0f; try { days = c.completionTime_days; } catch { }
            return new { cost = PriceRows(c), days, affordable = afford };
        }

        static object SlotRow(TIHabModuleState m)
        {
            if (m == null) return null;
            string occupied = null; try { occupied = m.moduleTemplate?.dataName; } catch { }
            return new { sector = SI(() => m.sectorNum), slot = SI(() => m.slot), occupiedBy = occupied, underConstruction = SB(() => m.underConstruction) };
        }

        static int SI(Func<int> g) { try { return g(); } catch { return 0; } }
        static bool SB(Func<bool> g) { try { return g(); } catch { return false; } }
        static float SF(Func<float> g) { try { return g(); } catch { return 0f; } }

        static object HabBuildPlan(string habName, string moduleName, bool allowReplace, out TIHabState hab, out TIHabModuleTemplate tpl, out TIHabModuleState slot, out TIResourcesCost earth, out TIResourcesCost space, out List<string> blockers)
        {
            var f = Router.RequirePlayer();
            hab = FindHab(habName);
            tpl = FindModuleTemplate(moduleName);

            bool researched = false; try { researched = tpl.FactionCanBuild(f); } catch { }
            bool habTypeOk = true; try { habTypeOk = tpl.habType == HabType.Any || tpl.habType == hab.habType; } catch { }
            slot = null; try { slot = hab.GetSlotForNewModule(tpl, allowUpgrades: true); } catch { }
            bool slotValid = false; try { slotValid = slot != null && slot.IsModuleValidForSlot(tpl); } catch { }
            bool replaces = false; string replacesWhat = null;
            try { if (slot != null && slot.hasModule) { replaces = true; replacesWhat = slot.moduleTemplate?.dataName; } } catch { }

            bool priceAsUpgrade = replaces && allowReplace;
            earth = null; space = null;
            try { earth = tpl.CostFromEarth(f, hab, priceAsUpgrade); } catch { }
            try { space = tpl.CostFromSpace(f, hab, priceAsUpgrade, substituteBoost: true); } catch { }

            blockers = new List<string>();
            var reasons = blockers;
            if (!researched) reasons.Add($"{ModuleName(tpl)} is not researched or not available to us");
            if (!habTypeOk) reasons.Add($"{ModuleName(tpl)} is for {tpl.habType} habs; {Router.Name(hab)} is a {hab.habType}");
            if (slot == null) reasons.Add("no slot is free for it");
            else if (!slotValid) reasons.Add("the game rejects that slot for this module");
            if (replaces && !allowReplace) reasons.Add($"the only slot the game picks already holds {replacesWhat} — building here REPLACES it (pass upgrade=true to do it on purpose)");

            int netPower = 0, netPowerWithBuilding = 0;
            try { netPower = hab.NetPower(false, false); } catch { }
            try { netPowerWithBuilding = hab.NetPower(true, false); } catch { }
            int modulePower = 0; try { modulePower = tpl.power; } catch { }
            int moduleCrew = 0; try { moduleCrew = tpl.crew; } catch { }
            bool isMine = false; try { isMine = tpl.mine; } catch { }
            bool isOnePerHab = false; try { isOnePerHab = tpl.onePerHab; } catch { }

            return new
            {
                hab = Router.Name(hab),
                habType = hab.habType.ToString(),
                module = tpl.dataName,
                moduleName = ModuleName(tpl),
                researched,
                habTypeOk,
                slot = SlotRow(slot),
                replacesExisting = replaces,
                replaces = replacesWhat,
                mineSlot = isMine,
                onePerHab = isOnePerHab,
                power = new { module = modulePower, habNetNow = netPower, habNetIncludingUnderConstruction = netPowerWithBuilding },
                crew = moduleCrew,
                fromEarth = CostRow(earth, f),
                inSpace = CostRow(space, f),
                ok = researched && habTypeOk && slotValid && (allowReplace || !replaces),
                upgradeAllowed = allowReplace,
                blockers = reasons,
                resources = Router.ResourcesOf(f),
            };
        }

        static object HabBuildCheck(string habName, string moduleName, bool upgrade)
        {
            TIHabState hab; TIHabModuleTemplate tpl; TIHabModuleState slot; TIResourcesCost earth, space; List<string> blockers;
            return HabBuildPlan(habName, moduleName, upgrade, out hab, out tpl, out slot, out earth, out space, out blockers);
        }

        /// pay: "earth" launches it (transfer time included), "space" builds from
        /// the stockpile with Boost covering the shortfall, "auto" (default)
        /// takes the cheaper-in-Boost option we can actually afford.
        static object HabBuild(string habName, string moduleName, string pay, bool upgrade)
        {
            var f = Router.RequirePlayer();
            TIHabState hab; TIHabModuleTemplate tpl; TIHabModuleState slot; TIResourcesCost earth, space; List<string> blockers;
            HabBuildPlan(habName, moduleName, upgrade, out hab, out tpl, out slot, out earth, out space, out blockers);
            if (blockers.Count > 0) throw new RouteError(409, $"cannot build {ModuleName(tpl)} at {Router.Name(hab)}: {string.Join("; ", blockers)}");

            string mode = (pay ?? "auto").ToLowerInvariant();
            TIResourcesCost chosen = null;
            bool earthOk = false, spaceOk = false;
            try { earthOk = earth != null && earth.CanAfford(f); } catch { }
            try { spaceOk = space != null && space.CanAfford(f); } catch { }
            if (mode == "earth") chosen = earth;
            else if (mode == "space") chosen = space;
            else
            {
                float eb = BoostOf(earth), sb = BoostOf(space);
                if (spaceOk && (!earthOk || sb <= eb)) { chosen = space; mode = "space"; }
                else if (earthOk) { chosen = earth; mode = "earth"; }
                else chosen = space != null && sb <= eb ? space : earth;
            }
            if (chosen == null) throw new RouteError(500, "the game did not price this module");
            bool afford = false; try { afford = chosen.CanAfford(f); } catch { }
            if (!afford) throw new RouteError(409, $"cannot afford {ModuleName(tpl)} {mode}: {Newtonsoft.Json.JsonConvert.SerializeObject(PriceRows(chosen))}");

            var before = Router.ResourcesOf(f);
            f.playerControl.StartAction(new BuildHabModuleAction(tpl, slot.sector, slot.slot, chosen));

            bool building = false; string done = null;
            try { building = slot.underConstruction; } catch { }
            try { done = slot.completionDate.ToString("yyyy-MM-dd"); } catch { }
            return new
            {
                hab = Router.Name(hab), module = tpl.dataName, moduleName = ModuleName(tpl),
                paidWith = mode, upgrade, cost = PriceRows(chosen), days = SF(() => chosen.completionTime_days),
                started = building, completionDate = done,
                slot = SlotRow(slot),
                display = building
                    ? $"{ModuleName(tpl)} under construction at {Router.Name(hab)} ({mode}), done {done}"
                    : $"{ModuleName(tpl)} ordered at {Router.Name(hab)} ({mode})",
                resourcesBefore = before, resourcesAfter = Router.ResourcesOf(f),
            };
        }

        static float BoostOf(TIResourcesCost c)
        {
            try { foreach (var rv in c?.resourceCosts ?? new List<ResourceValue>()) if (rv.resource == FactionResource.Boost) return rv.value; } catch { }
            return float.MaxValue;
        }

        static object PriceRows(TIResourcesCost cost)
        {
            var rows = new List<object>();
            try { foreach (var rv in cost?.resourceCosts ?? new List<ResourceValue>()) if (Math.Abs(rv.value) > 0.0001f) rows.Add(new { resource = rv.resource.ToString(), amount = rv.value }); } catch { }
            return rows;
        }

        static object InvestRow(TINationState n, TIFactionState f, PriorityType pt)
        {
            int max = 0; bool can = false; string why = null;
            try { can = n.CanDirectInvest(f, pt, out max); } catch (Exception e) { why = e.Message; }
            TIResourcesCost price = null; try { price = n.InvestmentPointDirectPurchasePrice(pt, f); } catch { }
            float required = 0f; try { required = n.GetRequiredInvestmentPointsForPriority(pt); } catch { }
            int affordable = 0;
            try { if (price != null && max > 0) { for (int k = max; k >= 1; k--) { if (price.MultiplyCost(k).CanAfford(f)) { affordable = k; break; } } } } catch { }
            int weight = 0; try { weight = n.controlPoints.Where(cp => cp.faction == f).Sum(cp => cp.GetControlPointPriority(pt, false)); } catch { }
            return new { priority = pt.ToString(), canInvest = can, maxIPsThisYear = max, pricePerIP = PriceRows(price), affordableIPs = affordable, pointsToCompleteOne = required, ourWeight = weight, note = why };
        }

        static object InvestCheck(string nation, string priority)
        {
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            int remaining = 0; try { remaining = n.MaxDirectInvestIPsRemainingThisYear(); } catch { }
            int annual = 0; try { annual = n.MaxAnnualDirectInvestIPs; } catch { }
            var rows = new List<object>();
            if (!string.IsNullOrEmpty(priority))
            {
                if (!Enum.TryParse<PriorityType>(priority, true, out var pt)) throw new RouteError(400, $"unknown priority '{priority}'");
                rows.Add(InvestRow(n, f, pt));
            }
            else foreach (var pt in Enums.PriorityTypes) { try { if (n.ValidPriority(pt)) rows.Add(InvestRow(n, f, pt)); } catch { } }
            return new { nation = Router.Name(n), executiveOurs = n.executiveFaction == f, annualCapIPs = annual, remainingThisYear = remaining, investmentPointsPerMonth = SafeF(() => n.BaseInvestmentPoints_month()), ourShare = SafeF(() => n.GetCouncilInvestmentPointShare(f)), priorities = rows, resources = Router.ResourcesOf(f) };
        }

        static float SafeF(Func<float> g) { try { return g(); } catch { return 0f; } }

        static object Invest(string nation, string priority, float ips)
        {
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            if (!Enum.TryParse<PriorityType>(priority, true, out var pt)) throw new RouteError(400, $"unknown priority '{priority}'");
            if (ips <= 0) throw new RouteError(400, "ips must be positive");
            if (!n.CanDirectInvest(f, pt, out int max)) throw new RouteError(409, $"direct investment in {pt} is not allowed in {Router.Name(n)} right now (annual cap remaining {max})");
            if (ips > max) throw new RouteError(409, $"only {max} investment points may still be bought in {Router.Name(n)} this year");
            var price = n.InvestmentPointDirectPurchasePrice(pt, f);
            var total = price.MultiplyCost(ips);
            if (!total.CanAfford(f)) throw new RouteError(409, $"cannot afford {ips:g} points: {Newtonsoft.Json.JsonConvert.SerializeObject(PriceRows(total))}");
            var before = Router.ResourcesOf(f);
            int remBefore = n.MaxDirectInvestIPsRemainingThisYear();
            f.playerControl.StartAction(new DirectInvestAction(f, n, pt, ips));
            return new
            {
                nation = Router.Name(n), priority = pt.ToString(), ips, cost = PriceRows(total),
                applied = n.MaxDirectInvestIPsRemainingThisYear() < remBefore,
                remainingThisYear = n.MaxDirectInvestIPsRemainingThisYear(),
                display = $"{ips:g} investment points into {pt} in {Router.Name(n)}",
                resourcesBefore = before, resourcesAfter = Router.ResourcesOf(f),
            };
        }

        // ---------- diplomacy (faction-level relations) ----------
        //
        // The nation panel's Relations pane stages RelationChange values and its
        // Accept button calls TINationState.HandleFactionLevelRelationshipChanges
        // for each, which pays the relationship-change cost and starts a
        // ConfirmPolicyAction with the matching policy option. We call the same
        // method. When the other nation's executive is also ours the policy
        // enacts immediately; otherwise the game queues a prompt to that
        // nation's AI, which answers with its own agree-chance roll later.

        static readonly Dictionary<string, RelationChange> RelationChanges = new Dictionary<string, RelationChange>
        {
            ["end_rivalry"] = RelationChange.RivalToNormal,
            ["propose_alliance"] = RelationChange.NormalToAlly,
            ["initiate_rivalry"] = RelationChange.NormalToRival,
            ["end_alliance"] = RelationChange.AllyToNormal,
        };

        static string Plain(string s) => string.IsNullOrEmpty(s) ? s : System.Text.RegularExpressions.Regex.Replace(s, "<[^>]+>", "").Trim();

        static object RelationCost(TIFactionState f)
        {
            try
            {
                var cost = TINationState.FactionLevelRelationShipChangeCost;
                var rows = new List<object>();
                bool affordable = true;
                foreach (var rv in cost.resourceCosts ?? new List<ResourceValue>())
                {
                    float have = 0f; try { have = f.GetCurrentResourceAmount(rv.resource); } catch { }
                    if (rv.value > have) affordable = false;
                    rows.Add(new { resource = rv.resource.ToString(), amount = rv.value, onHand = have });
                }
                return new { cost = rows, affordable };
            }
            catch (Exception e) { return new { error = e.Message }; }
        }

        static string CooldownUntil(TINationState n, TINationState other)
        {
            try
            {
                if (n.improveRelationsCooldowns != null && n.improveRelationsCooldowns.TryGetValue(other, out var until) && until > TITimeState.Now())
                    return until.ToString("yyyy-MM-dd");
            }
            catch { }
            return null;
        }

        static object NationRef(TINationState o, TIFactionState me) => new
        {
            nation = Router.Name(o), id = Router.Id(o),
            executive = o.executiveFaction != null ? Router.Name(o.executiveFaction) : null,
            executiveOurs = o.executiveFaction != null && o.executiveFaction == me,
        };

        static object Diplomacy(string nation)
        {
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            var rivals = n.rivals.Select(o =>
            {
                bool can = n.CanEndRivalry(o);
                float? chance = null; try { if (can) chance = StratPolicyResponseSelector.ChanceEndRivalry(n, o); } catch { }
                return new
                {
                    nation = Router.Name(o), id = Router.Id(o),
                    executive = o.executiveFaction != null ? Router.Name(o.executiveFaction) : null,
                    executiveOurs = o.executiveFaction != null && o.executiveFaction == f,
                    atWar = n.wars.Contains(o),
                    canEndRivalry = can,
                    autoConsent = can && o.executiveFaction != null && o.executiveFaction == n.executiveFaction,
                    endRivalryChance = chance,
                    improveRelationsCooldownUntil = CooldownUntil(n, o),
                    requirements = can ? null : Plain(n.CanEndRivalryFeedback(o)),
                };
            }).ToList();
            var allies = n.allies.Select(o => new
            {
                nation = Router.Name(o), id = Router.Id(o),
                executive = o.executiveFaction != null ? Router.Name(o.executiveFaction) : null,
                executiveOurs = o.executiveFaction != null && o.executiveFaction == f,
                canEndAlliance = n.CanEndAlliance(o),
            }).ToList();
            var eligibleAllies = new List<object>();
            try
            {
                foreach (var o in n.eligibleAlliances)
                {
                    float? chance = null; try { chance = StratPolicyResponseSelector.ChanceFormAlliance(n, o); } catch { }
                    eligibleAllies.Add(new { nation = Router.Name(o), id = Router.Id(o), executive = o.executiveFaction != null ? Router.Name(o.executiveFaction) : null, executiveOurs = o.executiveFaction != null && o.executiveFaction == f, allianceChance = chance });
                }
            }
            catch { }
            List<string> eligibleRivals = new List<string>();
            try { eligibleRivals = n.eligibleRivals.Select(Router.Name).Take(40).ToList(); } catch { }
            object federation = null;
            try { if (n.inFederation) federation = new { name = Router.Name(n.federation), members = n.federation.members.Select(Router.Name).ToList() }; } catch { }
            float cohesion = 0f, unrest = 0f, rivalsCohesion = 0f, warsCohesion = 0f;
            try { cohesion = n.cohesion; unrest = n.unrest; rivalsCohesion = n.rivalsImpactOnCohesion; warsCohesion = n.warsImpactOnCohesion; } catch { }
            return new
            {
                nation = Router.Name(n), id = Router.Id(n),
                executive = n.executiveFaction != null ? Router.Name(n.executiveFaction) : null,
                executiveOurs = n.executiveFaction == f,
                executiveConsolidated = SafeBoolN(() => n.ExecutivePowerConsolidated),
                cohesion, unrest, rivalsImpactOnCohesion = rivalsCohesion, warsImpactOnCohesion = warsCohesion,
                relationChangeCost = RelationCost(f),
                rivals, allies,
                wars = n.wars.Select(Router.Name).ToList(),
                federation,
                eligibleAllies, eligibleRivals,
                changes = RelationChanges.Keys.ToList(),
            };
        }

        static bool SafeBoolN(Func<bool> g) { try { return g(); } catch { return false; } }

        static object Relation(string nation, string target, string change)
        {
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            var t = FindNation(target);
            if (n == t) throw new RouteError(400, "nation and target must differ");
            if (n.executiveFaction != f) throw new RouteError(403, $"we do not hold the executive control point of {Router.Name(n)}");
            var key = (change ?? "").Trim().ToLowerInvariant().Replace("-", "_").Replace(" ", "_");
            if (!RelationChanges.TryGetValue(key, out var rc)) throw new RouteError(400, $"change must be one of: {string.Join(", ", RelationChanges.Keys)}");
            bool ok; string why; float? chance = null; bool needsConsent;
            switch (rc)
            {
                case RelationChange.RivalToNormal: ok = n.CanEndRivalry(t); why = n.CanEndRivalryFeedback(t); needsConsent = true; try { chance = StratPolicyResponseSelector.ChanceEndRivalry(n, t); } catch { } break;
                case RelationChange.NormalToAlly:  ok = n.CanAlly(t);        why = n.CanAllyFeedback(t);        needsConsent = true; try { chance = StratPolicyResponseSelector.ChanceFormAlliance(n, t); } catch { } break;
                case RelationChange.NormalToRival: ok = n.CanRival(t);       why = n.CanRivalFeedback(t);       needsConsent = false; break;
                default:                           ok = n.CanEndAlliance(t); why = n.CanEndAllianceFeedback(t); needsConsent = false; break;
            }
            if (!ok) throw new RouteError(409, $"{Router.Name(n)} cannot {key} with {Router.Name(t)}: {Plain(why)}");
            var costInfo = RelationCost(f);
            bool affordable = true; try { affordable = (bool)costInfo.GetType().GetProperty("affordable").GetValue(costInfo); } catch { }
            if (!affordable) throw new RouteError(409, $"cannot afford the relationship-change cost: {Newtonsoft.Json.JsonConvert.SerializeObject(costInfo)}");
            bool autoConsent = needsConsent && t.executiveFaction != null && t.executiveFaction == n.executiveFaction;
            var before = new { rivals = n.rivals.Select(Router.Name).ToList(), allies = n.allies.Select(Router.Name).ToList(), resources = Router.ResourcesOf(f) };
            n.HandleFactionLevelRelationshipChanges(t, rc);
            bool enacted;
            switch (rc)
            {
                case RelationChange.RivalToNormal: enacted = !n.rivals.Contains(t); break;
                case RelationChange.NormalToAlly:  enacted = n.allies.Contains(t); break;
                case RelationChange.NormalToRival: enacted = n.rivals.Contains(t); break;
                default:                           enacted = !n.allies.Contains(t); break;
            }
            var after = new { rivals = n.rivals.Select(Router.Name).ToList(), allies = n.allies.Select(Router.Name).ToList(), resources = Router.ResourcesOf(f) };
            return new
            {
                nation = Router.Name(n), target = Router.Name(t), change = key,
                enacted,
                pendingResponse = !enacted && needsConsent,
                autoConsent, chance,
                display = enacted ? "enacted" : (needsConsent ? $"proposed; {Router.Name(t)} decides on its next turn" + (chance.HasValue ? $" ({Router.Pct(chance.Value)} likely to agree)" : "") : "not applied"),
                before, after,
            };
        }

        // ---------- quicksave ----------

        /// The F5 quicksave: same path and same call the hotkey handler makes,
        /// including the game's own "saving is blocked" check.
        static object QuickSave()
        {
            Router.RequirePlayer();
            bool blocked = false;
            try { blocked = SaveMenuController.SavingIsBlocked(); } catch { }
            if (blocked) throw new RouteError(409, "the game reports saving is blocked right now (menu open, combat, or transition)");
            string path = StartMenuController.quickSaveFilepath;
            bool ok = GameStateManager.SaveAllGameStates(path, false);
            if (!ok) throw new RouteError(500, "SaveAllGameStates returned false");
            return new { saved = true, path, writtenAt = DateTime.Now.ToString("s") };
        }

        // ---------- main menu ----------

        static object Continue()
        {
            if (Router.Player() != null) throw new RouteError(409, "a campaign is already loaded");
            var menu = UnityEngine.Object.FindObjectOfType<StartMenuController>();
            if (menu == null) throw new RouteError(409, "start menu is not active");
            menu.ContinueGame();
            return new { continuing = true };
        }

        static object ControlPoints(string nation)
        {
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            return new { nation = Router.Name(n), id = Router.Id(n), controlPoints = n.controlPoints.Select(cp => CpInfo(cp, f)).ToList() };
        }

        static object ApplyPreset(string nation, int index, string preset)
        {
            var f = Router.RequirePlayer();
            var n = FindNation(nation);
            var cp = n.GetControlPoint(index) ?? throw new RouteError(404, $"{Router.Name(n)} has no control point {index}");
            if (cp.faction != f) throw new RouteError(403, $"control point {index} of {Router.Name(n)} is not ours (owner: {(cp.faction != null ? Router.Name(cp.faction) : "none")})");
            var tpl = TemplateManager.Find<TIPriorityPresetTemplate>(preset) ?? throw new RouteError(404, $"no preset '{preset}'; see /presets");
            n.ApplyInvestmentTemplateToControlPoint(index, tpl);
            return new { nation = Router.Name(n), controlPoint = CpInfo(cp, f), preset = tpl.dataName, applied = true };
        }

        // ---------- missions (phase 4) ----------

        static void RequireMissionPhase()
        {
            if (!TIMissionPhaseState.InMissionPhase())
                throw new RouteError(409, "not in the mission assignment phase");
        }

        static object CouncilorBrief(TICouncilorState c) => new
        {
            id = Router.Id(c), name = Router.Name(c),
            activeMission = c.activeMission != null ? c.activeMission.GetMyTemplate()?.dataName : null,
            target = c.activeMission?.target != null ? Router.Name(c.activeMission.target) : null,
            spend = c.activeMission != null ? c.activeMission.resources : 0f,
            location = c.location != null ? Router.Name(c.location) : null,
        };

        static object Assign(string councilor, string mission, string target, float spend)
        {
            RequireMissionPhase();
            var f = Router.RequirePlayer();
            var c = Router.FindCouncilor(councilor);
            if (c.detained) throw new RouteError(409, $"{Router.Name(c)} is detained");
            var m = Router.FindMission(c, mission);
            var t = Router.FindTarget(c, target, m);
            if (m.hasCost)
            {
                int max = c.CurrentMaxSliderSteps(m);
                float maxCost = m.cost.GetCost(max, c);
                if (max == 0) spend = maxCost; // flat cost: the game deducts exactly this, whatever was asked
                else if (spend < 0 || spend > maxCost + 0.001f) throw new RouteError(400, $"spend must be 0–{maxCost} {m.primaryResource}");
                var have = f.GetCurrentResourceAmount(m.primaryResource);
                if (spend > have) throw new RouteError(409, $"only {have} {m.primaryResource} available");
            }
            else spend = 0f;
            float chance = m.resolutionMethod.GetSuccessChance(m, c, t, spend);
            f.playerControl.StartAction(new AssignCouncilorToMission(c, m, t, spend));
            return new { assigned = true, councilor = CouncilorBrief(c), chance, display = Router.Pct(chance) };
        }

        static object Clear(string councilor)
        {
            RequireMissionPhase();
            var f = Router.RequirePlayer();
            var c = Router.FindCouncilor(councilor);
            var am = c.activeMission;
            if (am == null) return new { cleared = false, reason = "no active mission", councilor = CouncilorBrief(c) };
            // Same refund the game applies before replacing an assignment.
            var tpl = am.GetMyTemplate();
            if (tpl != null && tpl.hasCost && am.resources > 0f)
                f.AddToCurrentResource(am.resources, tpl.cost.resourceType);
            c.ClearActiveMission();
            return new { cleared = true, refunded = tpl != null && tpl.hasCost ? am.resources : 0f, councilor = CouncilorBrief(c) };
        }

        static object Confirm()
        {
            var f = Router.RequirePlayer();
            var phase = GameStateManager.MissionPhase();
            if (phase == null || !phase.phaseActive) throw new RouteError(409, "mission phase is not active");
            var unassigned = f.councilors.Where(c => c.activeMission == null && !c.detained).Select(Router.Name).ToList();
            f.playerControl.StartAction(new FinalizeCouncilorMissions(f));
            return new { confirmed = true, leftIdle = unassigned };
        }

        /// The councilor screen's permanent assignment toggle:
        /// SetCouncilorPermanentAssignment. When a mission completes the game
        /// sets repeatOrder = permanentAssignment, so the same mission and
        /// target are re-issued each phase (CanRepeatMission still applies:
        /// target valid, resources on hand). Turning it on ends defense mode.
        static object PermanentAssignment(string councilor, bool on)
        {
            var f = Router.RequirePlayer();
            var c = Router.FindCouncilor(councilor);
            bool before = c.permanentAssignment;
            f.playerControl.StartAction(new SetCouncilorPermanentAssignment(c, on));
            if (on && c.activeMission != null) f.playerControl.StartAction(new SetCouncilorRepeatMission(c, true));
            return new { councilor = Router.Name(c), permanentAssignment = new { before, after = c.permanentAssignment }, repeatOrder = c.repeatOrder, permanentDefenseMode = c.permanentDefenseMode, mission = CouncilorBrief(c), display = $"{Router.Name(c)} permanent assignment {(c.permanentAssignment ? "on" : "off")}" };
        }

        static object DefenseMode(string councilor, bool on)
        {
            var f = Router.RequirePlayer();
            var c = Router.FindCouncilor(councilor);
            f.playerControl.StartAction(new ToggleAutomateCouncilorAction(c, on));
            return new { councilor = Router.Name(c), permanentDefenseMode = on };
        }

        // ---------- argument helpers: JSON body first, query string second ----------

        static JObject Body(HttpListenerRequest req)
        {
            if (!req.HasEntityBody) return new JObject();
            using (var sr = new StreamReader(req.InputStream, req.ContentEncoding ?? System.Text.Encoding.UTF8))
            {
                var text = sr.ReadToEnd();
                if (string.IsNullOrWhiteSpace(text)) return new JObject();
                try { return JObject.Parse(text); } catch (Exception e) { throw new RouteError(400, $"bad JSON body: {e.Message}"); }
            }
        }
        static string Raw(JObject j, HttpListenerRequest req, string k) => j[k]?.ToString() ?? req.QueryString[k];
        static string Str(JObject j, HttpListenerRequest req, string k) => Raw(j, req, k) ?? throw new RouteError(400, $"missing parameter: {k}");
        static int Int(JObject j, HttpListenerRequest req, string k)
            => int.TryParse(Str(j, req, k), out var v) ? v : throw new RouteError(400, $"{k} must be an integer");
        static float Flt(JObject j, HttpListenerRequest req, string k, float dflt)
        {
            var s = Raw(j, req, k); if (s == null) return dflt;
            return float.TryParse(s, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var v) ? v : throw new RouteError(400, $"{k} must be a number");
        }
        static bool Bool(JObject j, HttpListenerRequest req, string k, bool dflt = true)
        {
            var s = (Raw(j, req, k) ?? (dflt ? "true" : "false")).ToLowerInvariant();
            return s == "1" || s == "true" || s == "on" || s == "yes";
        }
    }
}
