# Architecture and the approval boundary

The project has two ways to observe a campaign and several ways to present the result. The saved-state path works without a plugin. The live path runs in the game process. Interactive Claude Code uses the MCP server, while the optional watcher’s briefing backend is a separate path. [Entry points](../source/tiassist/__main__.py) · [Watcher session](../source/tiassist/session.py) · [Backend](../source/tiassist/llm.py)

![Source-verified architecture](../diagrams/architecture.drawio.png)

## Saved-state path

`saves.py` finds JSON or gzipped JSON files, waits through truncated writes and decodes them. `parse.Save` indexes objects and references. `parse.extract` produces the player-facing state, and `digest.render` turns it into Markdown. `SnapshotStore` records states by campaign, date, save name and modification time. `diff.py` compares snapshots and ranks alerts. The watcher polls for saves, so freshness depends on when the game writes one. [Reader](../source/tiassist/saves.py) · [Parser](../source/tiassist/parse.py#L233) · [History](../source/tiassist/history.py) · [Diffs](../source/tiassist/diff.py#L114)

Local game templates and localization supply reference lookups. They remain in the player’s installation. The package contains the lookup code and a synthetic fixture. The six offline MCP reads expose state, changes, alerts, history and reference search. History reads can initialize SQLite files. A separate unified report tied to the action that completes a phase is future work. [Reference code](../source/tiassist/reference.py) · [MCP source](../source/tiassist/mcp_server.py#L81)

## Live path

The BepInEx plugin listens at loopback port 8100. Its accept thread enqueues HTTP requests. Unity’s `Update` drains the queue and calls the router on the main thread. The Python bridge client uses a 20-second timeout and decodes JSON responses. The MCP server runs over stdio and exposes selected bridge methods as tools. [Plugin](../source/plugin/TIAssistBridge/Plugin.cs#L16) · [Client](../source/tiassist/bridge.py#L33) · [MCP entry](../source/tiassist/mcp_server.py#L378)

Mission odds call the game’s resolution method. Finance calls the faction’s own income and capacity methods. Research reads the global research leader and progress. These source calls explain why the bridge can expose computed information the save digest lacks. They leave compatibility with a later game build to be tested. [Odds](../source/plugin/TIAssistBridge/Router.cs) · [Finance](../source/plugin/TIAssistBridge/Router.cs#L52) · [Research](../source/plugin/TIAssistBridge/Writes.cs#L83)

Many writes dispatch native player actions, including research allocation, recruiting, investments and mission assignment. Several use other native methods instead. Nation priorities call `SetControlPointPriority`, presets call `ApplyInvestmentTemplateToControlPoint`, diplomacy calls `HandleFactionLevelRelationshipChanges`, and mission clearing applies a refund then calls `ClearActiveMission`. The broad historical description that every mutation uses `StartAction` is therefore too strong. [Priorities](../source/plugin/TIAssistBridge/Writes.cs#L268) · [Diplomacy](../source/plugin/TIAssistBridge/Writes.cs#L960) · [Clearing](../source/plugin/TIAssistBridge/Writes.cs#L1089)

## Approval and outcome boundaries

The workflow stores a proposal outside the game. A preview callback may capture costs, odds or current state. The player can approve from the second screen or in chat. Approval changes the row to `approved`, calls the action, then stores `executed` or `failed`. [Executor](../source/tiassist/actions.py#L227) · [Store](../source/tiassist/proposals.py#L77)

| Boundary | What the source enforces | What remains a convention or gap |
| --- | --- | --- |
| Human decision | Pending-state check before a decision | The model can call `approve_proposal`. A prompt tells it to wait for John. There is no independent proof of human approval. |
| Second screen | Approve/reject route and proposal ID | The default bind is all interfaces on port 8099, with no authentication in the handler. |
| Bridge access | Loopback binding | The bridge has no approval token or authentication. Some mutation paths also accept query parameters through GET. |
| Proposal freshness | Preview preserved at staging | No expiry, campaign fingerprint or comparison with the approved preview at execution |
| Repeated approval | Sequential re-decisions are refused | `get` then `UPDATE` is not an atomic conditional claim. Concurrent execution has no demonstrated at-most-once guarantee. |
| Response semantics | Exceptions are recorded as `failed` | A nonexceptional response becomes `executed`, even if its body describes a pending or unapplied outcome. |
| Partial execution | Individual result records | Several actions and batches can partly apply. There is no transaction across game actions. |

[Model instructions](../source/tiassist/mcp_server.py#L35) · [Web handler](../source/tiassist/server.py#L108) · [Default bind](../source/tiassist/config.py#L45) · [Dispatcher](../source/plugin/TIAssistBridge/Router.cs#L13) · [Proposal state change](../source/tiassist/proposals.py#L77)

`quicksave` and `continue_game` are additional direct operations. They write a save or load a campaign without staging. The historical campaign also used direct Python and standing instructions. The intended human-led practice and its technical enforcement must be assessed separately. [Direct tools](../source/tiassist/mcp_server.py#L340) · [Historical case](../evidence/campaign-research.md)

## Failure modes

![Actual proposal statuses and uncertain outcomes](../diagrams/approval-failures.drawio.png)

A successful HTTP response is an action receipt. A live reread or save diff supplies evidence about resulting state. A timeout can occur after a change reaches the game, and the queue does not cancel work merely because the client stopped waiting. A process interruption between approval and `finish` can leave an `approved` row without a final result. Blind replay would be unsafe. [Queue](../source/plugin/TIAssistBridge/Plugin.cs#L45) · [Timeout handling](../source/tiassist/bridge.py#L119) · [Completion](../source/tiassist/actions.py#L255)

The offline checks demonstrate sequential rejection and approval behavior, stale-preview acceptance, approval after a preview error, and a synthetic lost-response ambiguity. They use a stub, leaving Unity integration, concurrency and real save outcomes untested in this session. [Verification](../evidence/verification.md)
