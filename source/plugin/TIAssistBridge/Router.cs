using System;
using System.Collections.Generic;
using System.Linq;
using System.Net;
using PavonisInteractive.TerraInvicta;
using UnityEngine;

namespace TIAssistBridge
{
    /// Phase 1: read-only. Runs on the main thread only.
    class Router
    {
        public object Handle(HttpListenerRequest req)
        {
            var path = req.Url.AbsolutePath.TrimEnd('/');
            var q = req.QueryString;
            if (req.HttpMethod == "POST" || path.StartsWith("/research") || path.StartsWith("/nation") || path.StartsWith("/orgs/") || path.StartsWith("/hab/") || path.StartsWith("/councilor/") || path == "/recruits" || path == "/presets")
                return Writes.Handle(path, req);
            switch (path)
            {
                case "":
                case "/ping": return Ping();
                case "/state": return State();
                case "/councilors": return Councilors();
                case "/missions": return Missions(Q(q, "councilor"));
                case "/options": return Options(Q(q, "councilor"), Q(q, "target"));
                case "/odds": return Odds(Q(q, "councilor"), Q(q, "mission"), Q(q, "target"), q["spend"]);
                case "/orgs": return Orgs();
                case "/finance": return Finance();
                case "/habs": return Habs();
                case "/space/launchcost": return LaunchCost(q["body"] ?? "Mars", q["sites"], q["modules"]);
                default: throw new RouteError(404, $"no route: {path}");
            }
        }

        // ---------- routes ----------

        /// Live org market plus what each councilor holds. Rolled instance values
        /// (costs, incomes, stats) come off TIOrgState; a few are private fields,
        /// read by reflection rather than duplicating the template roll logic.
        static object Orgs()
        {
            var f = RequirePlayer();
            var market = (f.availableOrgs ?? new List<TIOrgState>()).Select(o => OrgInfo(o)).ToList();
            var held = f.councilors.Select(c => new
            {
                councilor = Name(c), administration = c.attributes.TryGetValue(CouncilorAttribute.Administration, out var adm) ? adm : 0,
                orgs = (c.orgs ?? new List<TIOrgState>()).Select(o => OrgInfo(o)).ToList(),
            }).ToList();
            var unassigned = (f.unassignedOrgs ?? new List<TIOrgState>()).Select(o => OrgInfo(o)).ToList();
            return new { faction = Name(f), market, held, unassigned, resources = Resources(f) };
        }

        /// Monthly income breakdown per resource, from the faction's own income
        /// methods (the numbers behind the top-bar tooltips), plus the control
        /// point capacity ledger.
        static object Finance()
        {
            var f = RequirePlayer();
            var resources = new[] { FactionResource.Money, FactionResource.Influence, FactionResource.Operations, FactionResource.Boost, FactionResource.Research, FactionResource.MissionControl };
            var rows = new Dictionary<string, object>();
            foreach (var r in resources)
            {
                float T(Func<float> g) { try { return g(); } catch { return float.NaN; } }
                rows[r.ToString()] = new
                {
                    stock = T(() => f.GetCurrentResourceAmount(r)),
                    netMonthly = T(() => f.GetMonthlyIncome(r)),
                    netDaily = T(() => f.GetNetDailyIncome(r)),
                    nations = T(() => f.GetMonthlyIncomeFromNations(r, true)),
                    nationsBeforeDeficit = T(() => f.GetMonthlyIncomeFromNations(r, false)),
                    councilorsAndOrgs = T(() => f.GetMonthlyIncomeFromCouncilors(r)),
                    hq = T(() => f.GetMonthlyIncomeFromHQ(r)),
                    habs = T(() => f.GetDailyIncomeFromHabs(r) * 30f),
                    diplomacy = T(() => f.GetNetMonthlyIncomeFromDiplomacy(r)),
                    unassignedOrgs = T(() => f.GetNegativeMonthlyIncomeFromUnassignedOrgs(r)),
                    ships = T(() => f.GetMonthlyNetIncomeFromShips(r)),
                    excessMissionControl = T(() => f.GetMonthlyIncomeFromExcessMissionControl(r)),
                };
            }
            object cap;
            try
            {
                cap = new
                {
                    capacity = f.GetControlPointMaintenanceFreebieCap(),
                    used = f.GetBaselineControlPointMaintenanceCost(false),
                    usedIncludingAbandoned = f.GetBaselineControlPointMaintenanceCost(true),
                    spare = f.AvailableCPCapSpace(),
                    annualInfluenceCost = f.GetAnnualControlPointMaintenanceCost(),
                    controlPoints = f.controlPoints != null ? f.controlPoints.Count : 0,
                };
            }
            catch (Exception e) { cap = new { error = e.Message }; }
            int mc = 0; try { mc = f.MissionControlIncome; } catch { }
            return new { faction = Name(f), incomes = rows, controlPointCap = cap, missionControlIncome = mc };
        }

        /// Our stations and bases with every module, its build state and dates.
        static object Habs()
        {
            var f = RequirePlayer();
            var habs = new List<object>();
            IEnumerable<TIHabState> all;
            try { all = GameStateManager.IterateByClass<TIHabState>().ToList(); } catch { all = new List<TIHabState>(); }
            foreach (var h in all)
            {
                TIFactionState owner = null;
                try { owner = h.ref_faction; } catch { }
                if (owner != f) { try { owner = h.coreFaction; } catch { } }
                if (owner != f) continue;
                string orbit = null; try { orbit = h.ref_orbit != null ? Name(h.ref_orbit) : null; } catch { }
                string site = null; try { site = h.habSite != null ? Name(h.habSite) : null; } catch { }
                int mc = 0; try { mc = h.MissionControlCost(true, f); } catch { }
                var modules = new List<object>();
                try
                {
                    foreach (var m in h.AllModuleStates())
                    {
                        if (m == null) continue;
                        string tpl = null; try { tpl = m.moduleTemplate?.dataName; } catch { }
                        if (string.IsNullOrEmpty(tpl)) continue;
                        bool done = false, building = false, powered = false; string doneDate = null;
                        try { done = m.completed; } catch { }
                        try { building = m.underConstruction; } catch { }
                        try { powered = m.powered; } catch { }
                        try { doneDate = m.completionDate.ToString("yyyy-MM-dd"); } catch { }
                        modules.Add(new { sector = SafeInt(() => m.sectorNum), module = tpl, completed = done, underConstruction = building, powered, completionDate = doneDate, startBuildDate = m.startBuildDate.ToString("yyyy-MM-dd") });
                    }
                }
                catch { }
                habs.Add(new
                {
                    id = Id(h), name = Name(h), tier = SafeInt(() => h.tier), type = h.habType.ToString(),
                    orbit, site, inEarthLEO = SafeBool(() => h.inEarthLEO), coreCompleted = h.anyCoreCompleted,
                    crew = SafeInt(() => h.crew), missionControlCost = mc,
                    sectors = h.sectors != null ? h.sectors.Count : 0,
                    freeSlots = h.sectors != null ? h.sectors.Sum(sec => Math.Max(0, sec.slots - (sec.habModules ?? new List<TIHabModuleState>()).Count(mm => { try { return mm?.moduleTemplate != null; } catch { return false; } }))) : 0,
                    modules,
                });
            }
            return new { faction = Name(f), habs, boost = f.GetCurrentResourceAmount(FactionResource.Boost), missionControlIncome = SafeInt(() => f.MissionControlIncome) };
        }

        /// What it costs, in the game's own numbers, to put things on a body:
        /// the probe (LaunchProbeOperation.EarthCost), an outpost core
        /// (FoundHabOperation.GetCostFromEarth) and chosen modules
        /// (TIHabModuleTemplate.CostFromEarth) at named sites, plus the generic
        /// transfer time from Earth. Read-only.
        static object LaunchCost(string bodyName, string siteList, string moduleList)
        {
            var f = RequirePlayer();
            var body = GameStateManager.IterateByClass<TISpaceBodyState>().FirstOrDefault(b => string.Equals(Name(b), bodyName, StringComparison.OrdinalIgnoreCase))
                       ?? throw new RouteError(404, $"no space body '{bodyName}'");
            object Rows(TIResourcesCost c)
            {
                var rows = new Dictionary<string, float>();
                try { foreach (var rv in c?.resourceCosts ?? new List<ResourceValue>()) if (Math.Abs(rv.value) > 0.0001f) rows[rv.resource.ToString()] = rv.value; } catch { }
                float days = 0f; try { days = c.completionTime_days; } catch { }
                return new { cost = rows, days };
            }
            object probe = null;
            try
            {
                var op = OperationsManager.operationsLookup[typeof(LaunchProbeOperation)] as LaunchProbeOperation;
                bool prospected = false; try { prospected = f.Prospected(body); } catch { }
                probe = new { prospected, earth = op != null ? Rows(op.EarthCost(f, body)) : null, space = op != null ? Rows(op.SpaceCost(f, body)) : null };
            }
            catch (Exception e) { probe = new { error = e.Message }; }
            var modules = (moduleList ?? "OutpostMiningComplex,FissionPile,SolarCollector").Split(',').Select(m => m.Trim()).Where(m => m.Length > 0).ToList();
            var wanted = (siteList ?? "").Split(',').Select(x => x.Trim()).Where(x => x.Length > 0).ToList();
            var sites = body.habSites.Where(h => wanted.Count == 0 || wanted.Any(w => Match(Name(h), w))).ToList();
            var siteRows = new List<object>();
            foreach (var site in sites)
            {
                object core = null; try { core = Rows(FoundHabOperation.GetCostFromEarth(site, f)); } catch (Exception e) { core = new { error = e.Message }; }
                var mods = new Dictionary<string, object>();
                foreach (var m in modules)
                {
                    try { var t = TemplateManager.Find<TIHabModuleTemplate>(m); mods[m] = t == null ? (object)new { error = "no module" } : Rows(t.CostFromEarth(f, site, false)); }
                    catch (Exception e) { mods[m] = new { error = e.Message }; }
                }
                float transfer = 0f; try { transfer = TISpaceObjectState.GenericTransferTimeFromEarthsSurface_d(f, site); } catch { }
                siteRows.Add(new { site = Name(site), id = Id(site), taken = site.hab != null, transferDaysFromEarth = transfer, core, modules = mods });
            }
            float boost = 0f, boostMonthly = 0f; try { boost = f.GetCurrentResourceAmount(FactionResource.Boost); boostMonthly = f.GetMonthlyIncome(FactionResource.Boost); } catch { }
            return new { body = Name(body), probe, boost, boostMonthly, sites = siteRows };
        }

        static int SafeInt(Func<int> g) { try { return g(); } catch { return 0; } }
        static bool SafeBool(Func<bool> g) { try { return g(); } catch { return false; } }

        static float PF(object o, string field)
        {
            try
            {
                var fi = o.GetType().GetField(field, System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public);
                return fi != null ? Convert.ToSingle(fi.GetValue(o)) : 0f;
            }
            catch { return 0f; }
        }

        static List<string> PL(object o, string field)
        {
            try
            {
                var fi = o.GetType().GetField(field, System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public);
                var v = fi?.GetValue(o) as System.Collections.IEnumerable;
                return v == null ? new List<string>() : v.Cast<object>().Select(x => x.ToString()).ToList();
            }
            catch { return new List<string>(); }
        }

        internal static object OrgInfo(TIOrgState o)
        {
            var cost = new Dictionary<string, float>();
            if (o.costMoney > 0) cost["Money"] = o.costMoney;
            if (o.costInfluence > 0) cost["Influence"] = o.costInfluence;
            if (o.costOps > 0) cost["Operations"] = o.costOps;
            if (o.costBoost > 0) cost["Boost"] = o.costBoost;
            var income = new Dictionary<string, float>();
            foreach (var kv in new[] { ("Money", "incomeMoney_month"), ("Influence", "incomeInfluence_month"), ("Operations", "incomeOps_month"), ("Boost", "incomeBoost_month"), ("Research", "incomeResearch_month") })
            { var v = PF(o, kv.Item2); if (Math.Abs(v) > 0.001f) income[kv.Item1] = v; }
            if (Math.Abs(o.incomeMissionControl) > 0.001f) income["MissionControl"] = o.incomeMissionControl;
            var stats = new Dictionary<string, int>();
            if (o.persuasion != 0) stats["Persuasion"] = o.persuasion;
            if (o.command != 0) stats["Command"] = o.command;
            if (o.investigation != 0) stats["Investigation"] = o.investigation;
            if (o.espionage != 0) stats["Espionage"] = o.espionage;
            if (o.administration != 0) stats["Administration"] = o.administration;
            if (o.science != 0) stats["Science"] = o.science;
            if (o.security != 0) stats["Security"] = o.security;
            var bonuses = new Dictionary<string, float>();
            foreach (var kv in new[] { ("Economy", o.economyBonus), ("Welfare", o.welfareBonus), ("Environment", o.environmentBonus), ("Knowledge", o.knowledgeBonus), ("Government", o.governmentBonus), ("Unity", o.unityBonus), ("Military", o.militaryBonus), ("Oppression", o.oppressionBonus), ("Spoils", o.spoilsBonus), ("SpaceDev", o.spaceDevBonus), ("Spaceflight", o.spaceflightBonus), ("MissionControl", o.MCBonus), ("Mining", o.miningBonus) })
                if (Math.Abs(kv.Item2) > 0.0001f) bonuses[kv.Item1] = kv.Item2;
            List<string> missions = new List<string>();
            try { missions = (o.missionsGranted ?? new List<TIMissionTemplate>()).Select(m => m.dataName).ToList(); } catch { }
            List<string> needsTraits = new List<string>();
            try { needsTraits = (o.requiredOwnerTraits ?? new List<TITraitTemplate>()).Select(t => t.dataName).ToList(); } catch { }
            return new
            {
                id = Id(o), name = Name(o), template = o.templateName, tier = o.tier,
                cost, income, stats, bonuses, projectSlots = o.projectCapacityGranted,
                missions, needsTraits, restricted = PL(o, "restrictedIdeologies"),
                holder = o.assignedCouncilor != null ? Name(o.assignedCouncilor) : null,
            };
        }

        static object Ping() => new
        {
            ok = true, plugin = "TIAssistBridge 0.11.0",
            unity = Application.unityVersion, game = Application.version, frame = Time.frameCount,
            inGame = Player() != null,
        };

        static object State()
        {
            var f = RequirePlayer();
            return new
            {
                faction = Name(f), factionId = Id(f),
                councilors = f.councilors.Count,
                idle = f.councilors.Count(c => c.activeMission == null && !c.detained),
                councilorNames = f.councilors.Select(Name).ToList(),
                inMissionPhase = TIMissionPhaseState.InMissionPhase(),
                resources = Resources(f),
            };
        }

        static object Councilors()
        {
            var f = RequirePlayer();
            return f.councilors.Select(c => new
            {
                id = Id(c), name = Name(c), type = c.typeTemplateName, xp = c.XP,
                detained = c.detained,
                permanentAssignment = SafeBool(() => c.permanentAssignment), repeatOrder = SafeBool(() => c.repeatOrder), defenseMode = SafeBool(() => c.permanentDefenseMode),
                location = c.location != null ? Name(c.location) : null,
                activeMission = c.activeMission != null ? MissionName(c.activeMission.GetMyTemplate()) : null,
                target = c.activeMission?.target != null ? Name(c.activeMission.target) : null,
                spend = c.activeMission != null ? c.activeMission.resources : 0f,
                attributes = c.attributes.ToDictionary(kv => kv.Key.ToString(), kv => kv.Value),
                missions = c.GetPossibleMissionList(filterForCouncilorConditions: true).Select(MissionName).ToList(),
            }).ToList();
        }

        static object Missions(string councilor)
        {
            var c = FindCouncilor(councilor);
            var list = c.GetPossibleMissionList(filterForCouncilorConditions: true);
            return new
            {
                councilor = Name(c), id = Id(c),
                missions = list.Select(m =>
                {
                    List<TIGameState> targets;
                    try { targets = m.GetValidTargets(c).ToList(); } catch (Exception e) { targets = null; Plugin.Log.LogWarning($"targets {MissionName(m)}: {e.Message}"); }
                    return new
                    {
                        mission = MissionName(m),
                        hasCost = m.hasCost, resource = m.hasCost ? m.primaryResource.ToString() : null,
                        maxSteps = m.hasCost ? c.CurrentMaxSliderSteps(m) : 0,
                        targetCount = targets?.Count,
                        targets = targets?.Take(60).Select(t => new { id = Id(t), name = Name(t) }).ToList(),
                    };
                }).ToList(),
            };
        }

        static object Options(string councilor, string target)
        {
            var c = FindCouncilor(councilor);
            var t = FindTarget(c, target);
            return new
            {
                councilor = Name(c), target = Name(t), targetId = Id(t),
                options = c.MissionOptionsForTarget(t).Select(o => new
                {
                    mission = MissionName(o.mission), chance = o.baseChance, display = o.baseChanceString,
                }).ToList(),
            };
        }

        static object Odds(string councilor, string mission, string target, string spend)
        {
            var c = FindCouncilor(councilor);
            var m = FindMission(c, mission);
            var t = FindTarget(c, target, m);
            var res = m.resolutionMethod;
            var rows = new List<object>();
            if (m.hasCost)
            {
                int max = c.CurrentMaxSliderSteps(m);
                for (int s = 0; s <= max; s++)
                {
                    float cost = m.cost.GetCost(s, c);
                    rows.Add(new { step = s, cost, chance = res.GetSuccessChance(m, c, t, cost) });
                }
            }
            float spendVal = 0f; float.TryParse(spend ?? "0", out spendVal);
            return new
            {
                councilor = Name(c), mission = MissionName(m), target = Name(t), targetId = Id(t),
                chance = res.GetSuccessChance(m, c, t, spendVal),
                display = Pct(res.GetSuccessChance(m, c, t, spendVal)),
                spend = spendVal, resource = m.hasCost ? m.primaryResource.ToString() : null,
                table = rows,
            };
        }

        internal static Dictionary<string, float> ResourcesOf(TIFactionState f) => Resources(f);

        static Dictionary<string, float> Resources(TIFactionState f)
        {
            var d = new Dictionary<string, float>();
            foreach (var r in Enums.FactionResources)
            {
                try { d[r.ToString()] = f.GetCurrentResourceAmount(r); } catch { }
            }
            return d;
        }

        internal static string Pct(float chance) => $"{UnityEngine.Mathf.RoundToInt(chance * 100f)}%";

        // ---------- lookup ----------

        internal static TIFactionState Player() => GameControl.control?.activePlayer;
        internal static TIFactionState RequirePlayer() => Player() ?? throw new RouteError(409, "no active campaign");

        static string Q(System.Collections.Specialized.NameValueCollection q, string k)
            => q[k] ?? throw new RouteError(400, $"missing query parameter: {k}");

        internal static string Name(TIGameState s) => s?.displayName ?? s?.templateName ?? "?";
        internal static string Id(TIGameState s) => s?.ID.ToString();
        internal static string MissionName(TIMissionTemplate m) => m?.dataName ?? "?";

        internal static bool Match(string haystack, string needle)
            => haystack != null && haystack.IndexOf(needle, StringComparison.OrdinalIgnoreCase) >= 0;

        internal static TICouncilorState FindCouncilor(string key)
        {
            var f = RequirePlayer();
            var hits = f.councilors.Where(c => Id(c) == key || string.Equals(Name(c), key, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hits.Count == 0) hits = f.councilors.Where(c => Match(Name(c), key)).ToList();
            if (hits.Count == 1) return hits[0];
            if (hits.Count == 0) throw new RouteError(404, $"no councilor matches '{key}'");
            throw new RouteError(409, $"ambiguous councilor '{key}': {string.Join(", ", hits.Select(Name))}");
        }

        internal static TIMissionTemplate FindMission(TICouncilorState c, string key)
        {
            var list = c.GetPossibleMissionList(filterForCouncilorConditions: true);
            var hits = list.Where(m => string.Equals(m.dataName, key, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hits.Count == 0) hits = list.Where(m => Match(m.dataName, key)).ToList();
            if (hits.Count == 1) return hits[0];
            if (hits.Count == 0) throw new RouteError(404, $"no mission matches '{key}' for {Name(c)}; have: {string.Join(", ", list.Select(MissionName))}");
            throw new RouteError(409, $"ambiguous mission '{key}': {string.Join(", ", hits.Select(MissionName))}");
        }

        internal static TIGameState FindTarget(TICouncilorState c, string key, TIMissionTemplate onlyFor = null)
        {
            var missions = onlyFor != null ? new List<TIMissionTemplate> { onlyFor } : c.GetPossibleMissionList(filterForCouncilorConditions: true);
            var pool = new Dictionary<string, TIGameState>();
            foreach (var m in missions)
            {
                IEnumerable<TIGameState> ts;
                try { ts = m.GetValidTargets(c); } catch { continue; }
                foreach (var t in ts) if (t != null) pool[Id(t)] = t;
            }
            var hits = pool.Values.Where(t => Id(t) == key || string.Equals(Name(t), key, StringComparison.OrdinalIgnoreCase)).ToList();
            if (hits.Count == 0) hits = pool.Values.Where(t => Match(Name(t), key)).ToList();
            if (hits.Count == 1) return hits[0];
            if (hits.Count == 0) throw new RouteError(404, $"no valid target matches '{key}' for {Name(c)}" + (onlyFor != null ? $" on {MissionName(onlyFor)}" : ""));
            throw new RouteError(409, $"ambiguous target '{key}': {string.Join(", ", hits.Take(12).Select(Name))}");
        }
    }
}
