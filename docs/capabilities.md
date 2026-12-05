# Capabilities at the recovered revision

The inventory below is derived from Python syntax at original commit `3a12b745bdb0d906673e1e46324467670ecbe438`. It identifies registered tools and their client paths. Registration proves an entry point exists. These tools were not called against a game during this presentation work. [Machine-readable inventory](../evidence/tool-inventory.json) · [Source](../source/tiassist/mcp_server.py)

There are **48 tools**. Six read saves, history or reference data. Nineteen read live bridge data. Eighteen stage proposals, covering 17 distinct action kinds. Two cause direct side effects. Three manage proposal records, including execution. The action catalogue has 18 kinds because defense mode has no MCP registration. [Catalogue](../source/tiassist/actions.py#L160)

| Tool | Capability | Client route or effect | Source |
| --- | --- | --- | --- |
| `campaign_state` | offline read | `—` | [line 99](../source/tiassist/mcp_server.py#L99) |
| `campaign_changes` | offline read | `—` | [line 111](../source/tiassist/mcp_server.py#L111) |
| `campaign_alerts` | offline read | `—` | [line 121](../source/tiassist/mcp_server.py#L121) |
| `campaign_history` | offline read | `—` | [line 131](../source/tiassist/mcp_server.py#L131) |
| `game_search` | offline read | `—` | [line 146](../source/tiassist/mcp_server.py#L146) |
| `game_lookup` | offline read | `—` | [line 159](../source/tiassist/mcp_server.py#L159) |
| `bridge_status` | live read | `GET /ping` | [line 181](../source/tiassist/mcp_server.py#L181) |
| `councilor_missions` | live read | `GET /missions` | [line 191](../source/tiassist/mcp_server.py#L191) |
| `councilor_options` | live read | `GET /options` | [line 200](../source/tiassist/mcp_server.py#L200) |
| `mission_odds` | live read | `GET /odds` | [line 211](../source/tiassist/mcp_server.py#L211) |
| `org_market` | live read | `GET /orgs` | [line 225](../source/tiassist/mcp_server.py#L225) |
| `finance` | live read | `GET /finance` | [line 229](../source/tiassist/mcp_server.py#L229) |
| `habs` | live read | `GET /habs` | [line 233](../source/tiassist/mcp_server.py#L233) |
| `research_options` | live read | `GET /research/full` | [line 237](../source/tiassist/mcp_server.py#L237) |
| `space_launch_cost` | live read | `GET /space/launchcost` | [line 241](../source/tiassist/mcp_server.py#L241) |
| `propose_launch_probe` | staging | `POST /space/probe on approval` | [line 245](../source/tiassist/mcp_server.py#L245) |
| `direct_invest_check` | live read | `GET /nation/invest/check` | [line 249](../source/tiassist/mcp_server.py#L249) |
| `propose_direct_invest` | staging | `POST /nation/invest on approval` | [line 253](../source/tiassist/mcp_server.py#L253) |
| `councilor_augments` | live read | `GET /councilor/augments` | [line 257](../source/tiassist/mcp_server.py#L257) |
| `propose_augment` | staging | `POST /councilor/augment on approval` | [line 261](../source/tiassist/mcp_server.py#L261) |
| `hab_build_check` | live read | `POST /hab/build/check` | [line 265](../source/tiassist/mcp_server.py#L265) |
| `propose_build_module` | staging | `POST /hab/build on approval` | [line 269](../source/tiassist/mcp_server.py#L269) |
| `recruits` | live read | `GET /recruits` | [line 273](../source/tiassist/mcp_server.py#L273) |
| `propose_recruit` | staging | `POST /recruit on approval` | [line 277](../source/tiassist/mcp_server.py#L277) |
| `research_selectable` | live read | `GET /research/selectable` | [line 281](../source/tiassist/mcp_server.py#L281) |
| `propose_set_project` | staging | `POST /research/project on approval` | [line 285](../source/tiassist/mcp_server.py#L285) |
| `research_slots` | live read | `GET /research` | [line 289](../source/tiassist/mcp_server.py#L289) |
| `nation_control_points` | live read | `GET /nation/controlpoints` | [line 293](../source/tiassist/mcp_server.py#L293) |
| `nation_diplomacy` | live read | `GET /nation/diplomacy` | [line 297](../source/tiassist/mcp_server.py#L297) |
| `priority_presets` | live read | `GET /presets` | [line 301](../source/tiassist/mcp_server.py#L301) |
| `propose_research_priority` | staging | `POST /research/priority on approval` | [line 305](../source/tiassist/mcp_server.py#L305) |
| `propose_nation_preset` | staging | `POST /nation/preset on approval` | [line 309](../source/tiassist/mcp_server.py#L309) |
| `propose_nation_priorities` | staging | `POST /nation/priorities on approval` | [line 313](../source/tiassist/mcp_server.py#L313) |
| `propose_abandon_nation` | staging | `POST /nation/abandon on approval` | [line 317](../source/tiassist/mcp_server.py#L317) |
| `org_check` | live read | `GET /orgs/check` | [line 321](../source/tiassist/mcp_server.py#L321) |
| `propose_buy_org` | staging | `POST /orgs/buy on approval` | [line 325](../source/tiassist/mcp_server.py#L325) |
| `propose_sell_org` | staging | `POST /orgs/sell on approval` | [line 329](../source/tiassist/mcp_server.py#L329) |
| `propose_end_rivalry` | staging | `POST /nation/relation on approval` | [line 333](../source/tiassist/mcp_server.py#L333) |
| `propose_relation_change` | staging | `POST /nation/relation on approval` | [line 337](../source/tiassist/mcp_server.py#L337) |
| `quicksave` | direct side effect | `POST /save` | [line 341](../source/tiassist/mcp_server.py#L341) |
| `continue_game` | direct side effect | `POST /continue` | [line 345](../source/tiassist/mcp_server.py#L345) |
| `propose_mission` | staging | `POST /mission/assign on approval` | [line 349](../source/tiassist/mcp_server.py#L349) |
| `propose_clear_mission` | staging | `POST /mission/clear on approval` | [line 353](../source/tiassist/mcp_server.py#L353) |
| `propose_confirm_missions` | staging | `POST /mission/confirm on approval` | [line 357](../source/tiassist/mcp_server.py#L357) |
| `propose_permanent_assignment` | staging | `POST /councilor/permanent on approval` | [line 361](../source/tiassist/mcp_server.py#L361) |
| `list_proposals` | proposal store | `—` | [line 365](../source/tiassist/mcp_server.py#L365) |
| `approve_proposal` | proposal store | `Executes the stored action` | [line 369](../source/tiassist/mcp_server.py#L369) |
| `reject_proposal` | proposal store | `—` | [line 373](../source/tiassist/mcp_server.py#L373) |

## How to interpret the table

- “Offline read” means the game plugin is unnecessary. History tools initialize a local SQLite store and may create its schema, so they can write local files. Template and localization reads require the player's own game installation. [History store](../source/tiassist/history.py#L42) · [Reference lookup](../source/tiassist/reference.py)
- `hab_build_check` uses HTTP POST to price and validate a build. The verb alone does not identify a game mutation. Conversely, the plugin does not consistently enforce HTTP methods for its mutation routes. [Dispatch](../source/plugin/TIAssistBridge/Router.cs#L13) · [Route switch](../source/plugin/TIAssistBridge/Writes.cs#L21)
- Staging stores a proposal. Some actions have no preview callback. A failed preview can also be stored and approved. The five catalogue kinds without previews are clearing a mission, confirming missions, selling an org, permanent assignment and defense mode. [Actions](../source/tiassist/actions.py#L227)
- `quicksave` writes a game save. `continue_game` loads one. Both bypass proposal staging. `approve_proposal` is available to the model and relies on an instruction to wait for John. [Instructions](../source/tiassist/mcp_server.py#L35) · [Direct tools](../source/tiassist/mcp_server.py#L340)

The C# dispatcher has **41 distinct nonempty route literals**, including routes with no direct MCP tool such as `/state`, `/councilors` and `/councilor/defensemode`. The empty path aliases `/ping`. These counts describe the source, and leave runtime compatibility with a changed game unverified. [Router](../source/plugin/TIAssistBridge/Router.cs#L13) · [Writes](../source/plugin/TIAssistBridge/Writes.cs#L21)
