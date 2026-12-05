"""Model Context Protocol server, so the campaign can be queried from any MCP
client — Claude Code, Claude Desktop, and the rest — instead of the web view.

Reads the save folder directly, and the snapshot database read-only. The watch
service is what records snapshots; if it has never run, the history tools have
nothing to compare against and say so.
"""

import json

from . import __version__
from . import diff as diff_mod
from . import digest as digest_mod
from . import parse, saves
from .actions import Proposer
from .bridge import Bridge, MissionNames, describe_error
from .proposals import ProposalStore
from .history import SnapshotStore, campaign_id
from .names import Names
from .reference import Reference

INSTRUCTIONS = """Tools for a live Terra Invicta campaign, read from the player's
save files.

`campaign_state` is the current position, `campaign_changes` is what moved since
the previous save, and `campaign_alerts` is the ranked short list of things
wanting attention. `game_search` and `game_lookup` read the game's own template
and localization data, so rules questions can be answered from the game rather
than from recollection — prefer them over answering a mechanics question
directly, and say so when a lookup finds nothing.

`bridge_status`, `councilor_missions`, `councilor_options`, `mission_odds` and
`nation_diplomacy` talk to a plugin inside the running game and return live values the game
itself computes — mission success chances above all. They work only while
Terra Invicta is running with a campaign loaded; when it is not, they say so
in one line. Prefer `mission_odds` over estimating a success chance.

Acting on the game is propose-then-approve. `propose_*` tools stage an action
with a live preview and return its id; nothing happens in the game until the
player approves — on the second screen, or by telling you to, after which you
call `approve_proposal`. Never call `approve_proposal` on your own initiative,
and never describe a proposal as done until its status is `executed`."""


class CampaignSource:
    """Parses the newest save, caching until the file changes."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.names = Names(cfg.localization_dir)
        self.reference = Reference(cfg.templates_dir, self.names)
        self._key = None
        self._state = None
        self._path = None

    def state(self):
        path = saves.newest_save(self.cfg.save_dir)
        if path is None:
            return None, None
        key = (str(path), path.stat().st_mtime)
        if key != self._key:
            data = saves.read_save_when_settled(path)
            self._state = parse.extract(parse.Save(data), self.names, self.cfg.log_lines)
            self._key = key
            self._path = path
        return self._state, self._path

    def store(self):
        return SnapshotStore(self.cfg.db_path) if self.cfg.db_path else SnapshotStore()

    def changes(self, state):
        store = self.store()
        try:
            previous = store.previous(campaign_id(state), state.get("days_in_campaign") or 0)
        finally:
            store.close()
        return diff_mod.diff_states(previous["state"] if previous else None, state)


def build(cfg):
    from mcp.server.mcpserver import MCPServer

    source = CampaignSource(cfg)
    server = MCPServer(name="terra-invicta", version=__version__,
                       instructions=INSTRUCTIONS)

    def _require_state():
        state, path = source.state()
        if state is None:
            raise ValueError(f"No Terra Invicta saves found in {cfg.save_dir}")
        return state, path

    @server.tool(
        description="The current position in the player's Terra Invicta campaign: "
                    "date, faction, resources, councilors and their assignments, "
                    "control points held, nations in play, research, objectives, "
                    "standings, and the recent in-game log. Returns Markdown."
    )
    def campaign_state() -> str:
        state, path = _require_state()
        return f"_Save: {path.name}_\n\n" + digest_mod.render(state)

    @server.tool(
        description="What changed between the current save and the previous "
                    "snapshot of the same campaign: resource movement, councilor "
                    "and mission outcomes, control points taken or lost, rival "
                    "standings, research and objectives completed, and new log "
                    "entries. Requires the tiassist watch service to have recorded "
                    "at least one earlier snapshot. Returns Markdown."
    )
    def campaign_changes() -> str:
        state, _ = _require_state()
        return diff_mod.render(source.changes(state))

    @server.tool(
        description="The ranked short list of things wanting the player's "
                    "attention right now, each with a level of high, good, info "
                    "or low. Combines changes since the last save with standing "
                    "conditions such as an idle councilor."
    )
    def campaign_alerts() -> str:
        state, _ = _require_state()
        found = diff_mod.alerts(source.changes(state), state)
        return json.dumps(found, indent=2) if found else "[]"

    @server.tool(
        description="Recorded campaigns and how many snapshots exist for each, "
                    "with the latest in-game date reached. Useful for telling "
                    "separate playthroughs apart."
    )
    def campaign_history() -> str:
        store = source.store()
        try:
            campaigns = store.campaigns()
        finally:
            store.close()
        return json.dumps(campaigns, indent=2) if campaigns else "No snapshots recorded yet."

    @server.tool(
        description="Search Terra Invicta's own game data by name — techs, "
                    "projects, orgs, missions, traits, councilor types, hab "
                    "modules, objectives, effects, nations, factions, drives and "
                    "narrative events. Returns matching ids to pass to "
                    "game_lookup. Optionally restrict to one kind."
    )
    def game_search(query: str, kind: str = "", limit: int = 10) -> str:
        hits = source.reference.search(query, kind or None, max(1, min(limit, 50)))
        if not hits:
            kinds = ", ".join(source.reference.kinds())
            return f"No match for {query!r}. Available kinds: {kinds}"
        return json.dumps(hits, indent=2)

    @server.tool(
        description="The full record for one entry in Terra Invicta's game data, "
                    "by its id from game_search: display name, the game's own "
                    "summary and description text, and its template fields such "
                    "as research cost, prerequisites and effects."
    )
    def game_lookup(id: str, kind: str = "") -> str:
        record = source.reference.get(id, kind or None)
        if record is None:
            return f"No entry with id {id!r}. Use game_search to find the right id."
        return json.dumps(record, indent=2, ensure_ascii=False)

    # ---- live bridge (read-only, phase 1) ----

    bridge = Bridge(getattr(cfg, "bridge_url", None) or "http://127.0.0.1:8100")
    mission_names = MissionNames(source.names)

    def _bridge(call):
        try:
            return json.dumps(mission_names.decorate(call()), indent=2, ensure_ascii=False)
        except Exception as e:  # offline, bad name, no campaign
            return describe_error(e)

    @server.tool(
        description="Whether the in-game bridge is reachable: game running, "
                    "plugin loaded, and a campaign in memory. Cheap; call it "
                    "before the other bridge tools if unsure."
    )
    def bridge_status() -> str:
        return _bridge(bridge.ping)

    @server.tool(
        description="Live from the running game: the missions a councilor can "
                    "run right now, each with its resource cost, slider range "
                    "and the valid targets (first 60). Councilor by name, "
                    "partial match accepted. Mission ids come back with their "
                    "display names beside them."
    )
    def councilor_missions(councilor: str) -> str:
        return _bridge(lambda: bridge.missions(councilor))

    @server.tool(
        description="Live from the running game: every mission a councilor "
                    "could run against one target, with the game's own success "
                    "chance for each. Target is a nation, councilor, org, "
                    "region or asset by name."
    )
    def councilor_options(councilor: str, target: str) -> str:
        return _bridge(lambda: bridge.options(councilor, target))

    @server.tool(
        description="Live from the running game: the success chance for one "
                    "councilor, mission and target, computed by the game's own "
                    "resolution code, plus a table of chance against resource "
                    "spend for missions that take a slider. Mission accepts the "
                    "display name (\"Control Nation\") or the id. Optional spend "
                    "is the resource amount to evaluate."
    )
    def mission_odds(councilor: str, mission: str, target: str, spend: float = 0) -> str:
        return _bridge(lambda: bridge.odds(councilor, mission_names.resolve(mission), target, spend or None))

    # ---- staged actions (phases 2–5) ----

    proposer = Proposer(ProposalStore(cfg.proposals_path or None), bridge, mission_names)

    def _p(fn):
        try:
            return json.dumps(fn(), indent=2, ensure_ascii=False)
        except Exception as e:
            return describe_error(e) if "Bridge" in type(e).__name__ else f"{type(e).__name__}: {e}"

    @server.tool(description="Live from the running game: the org marketplace right now — each org's rolled cost, monthly incomes, councilor stat bonuses, priority bonuses, project slots, granted missions, required traits and restricted ideologies — plus what each councilor already holds and their Administration.")
    def org_market() -> str:
        return _bridge(bridge.orgs)

    @server.tool(description="Live from the running game: monthly income per resource (Money, Influence, Operations, Boost, Research, Mission Control) broken down into nations (with and without the control point deficit), councilors and their orgs, HQ, habs, diplomacy, unassigned-org upkeep and ships — the numbers behind the game's top-bar tooltips — plus the control point capacity ledger: capacity, used, spare, annual Influence cost.")
    def finance() -> str:
        return _bridge(bridge.finance)

    @server.tool(description="Live from the running game: our stations and bases — orbit or site, tier, crew, Mission Control cost, free module slots, and every module with whether it is complete, under construction or unpowered and its completion date. Also current Boost and Mission Control income.")
    def habs() -> str:
        return _bridge(bridge.habs)

    @server.tool(description="Live from the running game, the full research picture: the three global tech slots by name with cost, accumulated progress, our contribution, the leading faction and completion date; our project slots with progress and completion date (slots 4 and 5 are org-granted and hab-granted and are reported as locked until an org with project capacity or a lab module unlocks them — a locked slot is not an idle one); every global tech and faction project that could be picked right now with cost, category and prerequisites; finished techs; and research income per month.")
    def research_options() -> str:
        return _bridge(bridge.research_full)

    @server.tool(description="Live from the running game: what it costs to go to a space body, in the game's own numbers — the prospector probe (Boost, Money, days to survey, whether already prospected), and at named hab sites (comma-separated, or all) the outpost core and chosen modules (default OutpostMiningComplex, FissionPile, SolarCollector) launched from Earth, with transfer time and whether the site is taken. Founding an outpost requires the body to be prospected first.")
    def space_launch_cost(body: str, sites: str = "", modules: str = "") -> str:
        return _bridge(lambda: bridge.launch_cost(body, sites or None, modules or None))

    @server.tool(description="Stage launching a prospector probe to a space body for approval — the body's Launch Prospector Probe operation. Refuses if the body is already prospected, a probe is en route, the game does not offer it, or it is unaffordable. Preview carries the game's price and survey time.")
    def propose_launch_probe(body: str) -> str:
        return _p(lambda: proposer.propose("launch_probe", body=body))

    @server.tool(description="Live from the running game: direct investment into a nation — the annual cap on bought investment points, how many remain this year, and for each priority (or one named priority) whether we may invest, the price per point in Money/Influence/Operations, how many points we can afford, and how many points complete one unit of that priority. Boost is the priority named LaunchFacilities.")
    def direct_invest_check(nation: str, priority: str = "") -> str:
        return _bridge(lambda: bridge.invest_check(nation, priority or None))

    @server.tool(description="Stage buying investment points into a nation's priority for approval — the nation panel's Invest button. priority is the internal name (LaunchFacilities for Boost, Unity, Knowledge, Economy, MissionControl, ...); ips is the number of points. Refuses beyond the nation's annual cap or beyond what we can afford. Check direct_invest_check first.")
    def propose_direct_invest(nation: str, priority: str, ips: float) -> str:
        return _p(lambda: proposer.propose("direct_invest", nation=nation, priority=priority, ips=ips))

    @server.tool(description="Live from the running game: a councilor's augment screen — XP on hand, attributes, traits, control-point-cap contribution (Persuasion + Command + Administration), and every option the game offers: +1 to an attribute (flat XP) or a trait to gain, upgrade or remove, with XP and resource costs and affordability. Coup and Increase Unrest roll on Command; Control Nation and Public Campaign on Persuasion; Purge on Espionage.")
    def councilor_augments(councilor: str) -> str:
        return _bridge(lambda: bridge.augments(councilor))

    @server.tool(description="Stage spending a councilor's XP for approval — the augment screen's button. Give exactly one of stat (Persuasion, Command, Administration, Science, Investigation, Espionage, Security) for +1, or trait (name or id) to gain/upgrade/remove. Preview carries the option's cost and affordability.")
    def propose_augment(councilor: str, stat: str = "", trait: str = "") -> str:
        return _p(lambda: proposer.propose("augment_councilor", councilor=councilor, stat=stat, trait=trait))

    @server.tool(description="Live from the running game: price and validate a hab module before building it — the slot the game would use, whether it would replace an existing module (a base has only ONE mine slot), cost from Earth (transfer time included) versus built in space from the stockpile with Boost covering the shortfall, the module's power and crew, and any blockers.")
    def hab_build_check(hab: str, module: str, upgrade: bool = False) -> str:
        return _bridge(lambda: bridge.hab_build_check(hab, module, upgrade))

    @server.tool(description="Stage building a module at one of our habs for approval. pay: 'earth', 'space' (stockpile first, Boost covers the shortfall) or 'auto' (default: the cheaper in Boost that we can afford). Set upgrade=true to REPLACE the module already in the slot the game picks — that is how a core upgrade (Outpost Core to Settlement Core, Platform Core to Orbital Core) or a mine upgrade is done; the game then prices it at the two-thirds upgrade rate. Preview shows both prices, the slot, and anything blocking it.")
    def propose_build_module(hab: str, module: str, pay: str = "auto", upgrade: bool = False) -> str:
        return _p(lambda: proposer.propose("build_hab_module", hab=hab, module=module, pay=pay, upgrade=upgrade))

    @server.tool(description="Live from the running game: the recruit screen — council size and cap (4, +1 Clandestine Cells, +1 Covert Operations, max 6), empty slots, and each candidate's class, attributes, cap contribution, traits, missions (flags for Increase Unrest and Coup), and hire cost.")
    def recruits() -> str:
        return _bridge(bridge.recruits)

    @server.tool(description="Stage hiring a recruit candidate for approval — the recruit screen's button. Refuses when the council is full or the hire cost is unaffordable. Check recruits first.")
    def propose_recruit(councilor: str) -> str:
        return _p(lambda: proposer.propose("recruit_councilor", councilor=councilor))

    @server.tool(description="Live from the running game: exactly what the project picker offers for a project slot (3 = HQ, 4 = org-granted, 5 = hab-granted; omit for the best empty slot) — the game's own SelectableProjects list with names, categories and costs — plus each slot's state and whether it needs a new project. Use this to see why a project does or does not appear in the in-game picker.")
    def research_selectable(slot: int = -1) -> str:
        return _bridge(lambda: bridge.selectable_projects(slot if slot >= 0 else None))

    @server.tool(description="Stage putting a project into a research slot for approval — the picker's Select Project button. Project by display name or id (e.g. 'Outpost Mining Complex' or Project_OutpostMiningComplex); slot 3, 4 or 5. Refuses locked slots and projects the picker would not offer.")
    def propose_set_project(slot: int, project: str) -> str:
        return _p(lambda: proposer.propose("set_project", slot=slot, project=project))

    @server.tool(description="Live from the running game: the six research slots (0–2 global techs, 3–5 faction projects), what is in each, and its priority weight 0–3.")
    def research_slots() -> str:
        return _bridge(bridge.research)

    @server.tool(description="Live from the running game: a nation's control points — index, type, owner, whether it is ours and whether it is the executive point.")
    def nation_control_points(nation: str) -> str:
        return _bridge(lambda: bridge.control_points(nation))

    @server.tool(description="Live from the running game: a nation's diplomacy — who holds its executive, its rivals (each with whether the rivalry can be ended now, whether the other side is also ours so consent is automatic, the game's own agree chance otherwise, and any cooldown), allies, wars, federation, nations it could ally with or declare rivals, and the Influence cost of a relationship change. Rivalries block alliances and federation and allow war; they also cost cohesion.")
    def nation_diplomacy(nation: str) -> str:
        return _bridge(lambda: bridge.diplomacy(nation))

    @server.tool(description="The priority preset names the game knows, for apply_nation_preset.")
    def priority_presets() -> str:
        return _bridge(bridge.presets)

    @server.tool(description="Stage a research priority change for the player's approval: slot 0–5, weight 0–3. Returns the proposal with a preview of the current slots.")
    def propose_research_priority(slot: int, value: int) -> str:
        return _p(lambda: proposer.propose("set_research_priority", slot=slot, value=value))

    @server.tool(description="Stage applying a priority preset to one of our control points for approval. Use nation_control_points for the index and priority_presets for names.")
    def propose_nation_preset(nation: str, control_point: int, preset: str) -> str:
        return _p(lambda: proposer.propose("apply_nation_preset", nation=nation, control_point=control_point, preset=preset))

    @server.tool(description="Stage setting individual priority weights on one of our control points, e.g. {\"Economy\": 2, \"Knowledge\": 3}. Pass priorities as a JSON object string. Use nation_control_points to see the current values.")
    def propose_nation_priorities(nation: str, control_point: int, priorities: str) -> str:
        return _p(lambda: proposer.propose("set_nation_priorities", nation=nation, control_point=control_point, priorities=json.loads(priorities)))

    @server.tool(description="Stage abandoning ALL our control points in a nation for approval — the in-game Abandon Nation button. The points keep their owner but give no benefits, are easier to purge, and cost nothing against the control point cap for the abandon period. auto_renew mirrors the Auto-Renew Abandon checkbox.")
    def propose_abandon_nation(nation: str, auto_renew: bool = False) -> str:
        return _p(lambda: proposer.propose("abandon_nation", nation=nation, auto_renew=auto_renew))

    @server.tool(description="Live from the running game: whether an org on the market (or in our unassigned pool) can be bought for a councilor — its full record, the cost after discounts, whether we can afford it, and the councilor's eligibility (traits, ideology) and spare Administration capacity, with the game's own reason if not. Use org_market to see names first.")
    def org_check(org: str, councilor: str = "") -> str:
        return _bridge(lambda: bridge.org_check(org, councilor or None))

    @server.tool(description="Stage buying an org for approval — the org screen's buy button. Org by name from org_market; councilor by name, or leave empty to buy into the faction pool. The preview carries cost, affordability, eligibility and capacity.")
    def propose_buy_org(org: str, councilor: str = "") -> str:
        return _p(lambda: proposer.propose("buy_org", org=org, councilor=councilor))

    @server.tool(description="Stage selling an org for approval: an org a councilor holds (councilor by name) or one in the faction pool (councilor empty). The game refuses if the org is powering a mission in progress.")
    def propose_sell_org(org: str, councilor: str = "") -> str:
        return _p(lambda: proposer.propose("sell_org", org=org, councilor=councilor))

    @server.tool(description="Stage ending the rivalry between two nations for approval — the nation panel's Relations → Normal → Accept. We must hold the first nation's executive control point; it costs the relationship-change fee in Influence. If we also hold the target's executive it enacts immediately on approval; otherwise the target's government decides on its next turn with the chance shown in the preview. Check nation_diplomacy first.")
    def propose_end_rivalry(nation: str, target: str) -> str:
        return _p(lambda: proposer.propose("relation_change", nation=nation, target=target, change="end_rivalry"))

    @server.tool(description="Stage any faction-level relation change for approval: change is end_rivalry, propose_alliance, initiate_rivalry or end_alliance, from `nation` (whose executive we hold) toward `target`. Same rules and cost as propose_end_rivalry; alliances need the target's consent, rivalry declarations and alliance endings do not.")
    def propose_relation_change(nation: str, target: str, change: str) -> str:
        return _p(lambda: proposer.propose("relation_change", nation=nation, target=target, change=change))

    @server.tool(description="Write the game's Quicksave right now — the same call the F5 hotkey makes, to the same Quicksave file. Not staged: it changes nothing inside the campaign. Use it before reading campaign_changes when the player asks for an update, so the read reflects the live game. Refuses if the game says saving is blocked.")
    def quicksave() -> str:
        return _bridge(bridge.quicksave)

    @server.tool(description="From the game's main menu, load the most recent save — the Continue button. Not staged: it changes nothing inside a campaign. Refuses if a campaign is already loaded.")
    def continue_game() -> str:
        return _bridge(bridge.continue_game)

    @server.tool(description="Stage a councilor mission assignment for approval, with the game's own success chance in the preview. Mission by display name or id; spend is the resource amount for slider missions. Only valid during the mission assignment phase.")
    def propose_mission(councilor: str, mission: str, target: str, spend: float = 0) -> str:
        return _p(lambda: proposer.propose("assign_mission", councilor=councilor, mission=mission, target=target, spend=spend))

    @server.tool(description="Stage clearing a councilor's current assignment (resources refunded) for approval.")
    def propose_clear_mission(councilor: str) -> str:
        return _p(lambda: proposer.propose("clear_mission", councilor=councilor))

    @server.tool(description="Stage confirming this phase's mission assignments — the equivalent of the in-game Complete Assignments button — for approval.")
    def propose_confirm_missions() -> str:
        return _p(lambda: proposer.propose("confirm_missions"))

    @server.tool(description="Stage turning a councilor's permanent assignment on or off for approval — the game re-issues the councilor's current mission and target every phase while it is on (if the target stays valid and resources suffice). Turning it on ends defense mode for that councilor.")
    def propose_permanent_assignment(councilor: str, on: bool = True) -> str:
        return _p(lambda: proposer.propose("set_permanent_assignment", councilor=councilor, on=on))

    @server.tool(description="Proposals and their status: pending, approved, rejected, executed, failed. Optional status filter.")
    def list_proposals(status: str = "") -> str:
        return _p(lambda: proposer.store.list(status or None))

    @server.tool(description="Execute a pending proposal in the game. ONLY after the player has explicitly approved it in conversation; the second screen is the other way to approve. Returns the proposal with the bridge's result and final status.")
    def approve_proposal(id: str) -> str:
        return _p(lambda: proposer.approve(id))

    @server.tool(description="Mark a pending proposal rejected.")
    def reject_proposal(id: str) -> str:
        return _p(lambda: proposer.reject(id))

    return server


def run(cfg):
    build(cfg).run("stdio")
