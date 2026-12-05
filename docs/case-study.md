# A research choice with a deadline

John’s immediate aim was to choose **Unity Movements** as the next global technology. The wider concern was political capacity — how much national control the Resistance could support. The decision required connecting a shared research race with the faction’s private development projects. The historical record shows both an unsuccessful attempt and a later reported success. [Cleaned case evidence](../evidence/campaign-research.md)

## The rule a new player needs

Several factions contribute to a global technology. Its result becomes available globally, while the largest contributor chooses the next subject for that research slot. Faction projects use the same research income to develop benefits for their own faction. Finishing a technology sooner and winning its contribution race are different goals. [Official technology guide](https://wiki.hoodedhorse.com/Terra_Invicta/Technology)

The UI distributes this information across research slots, contribution progress, project choices and the capacity problem those choices might address. The recovered transcript describes research-screen and project-picker screenshots elsewhere in the campaign. Those images were outside recovery scope and do not establish the exact screen John saw during this decision. The presentation therefore uses labeled diagrams and a reconstruction from notes.

## What the tools combined

`research_options` calls `/research/full`, whose source returns global progress, the player’s contribution, the leading faction, weights, completion estimates and faction-project slots. `finance` separately returns the control-point capacity ledger. `research_selectable` queries the game’s actual project picker, including locked slots. These are source-verified capabilities at the recovered revision. Their numerical historical outputs below are preserved as assistant reports in a rendered transcript. [MCP tools](../source/tiassist/mcp_server.py#L224) · [Research implementation](../source/plugin/TIAssistBridge/Writes.cs#L83) · [Capacity ledger](../source/plugin/TIAssistBridge/Router.cs#L52)

| Step | What the record says | What it establishes |
| --- | --- | --- |
| Situation | The Protectorate had chosen Biotechnology after leading the preceding technology. Another faction led Kinetics Warfare Doctrine by 544 contribution points to the Resistance’s 315. | Claude’s reported reason to stop funding a race it judged unwinnable |
| Initial proposal | `p-60c0ee` raised Biotechnology to weight 3. `p-507a76` lowered Kinetics to 0. | An explicit allocation proposal tied to John’s intended next pick |
| John’s decision | John approved the pending group in chat. | A recorded player instruction, without independent identity authentication in the software |
| First readback | Claude reported the new weights and an earlier completion estimate. | A transcript report of a live read, with raw tool output absent |
| Revised proposal | At 794 of 1,500 total research, with 141 from the Resistance, Claude reported that the Protectorate still led. `p-866be8` and `p-1643f2` paused faction slots 3 and 4 to redirect about 812 research per month. | The observation that changed the allocation decision and its cost to private projects |
| John’s decision | “approve all” | Approval of the revised group in the transcript |
| First outcome | Biotechnology completed, and the slot moved to Space Agriculture. Claude concluded the pick had been lost, conditional on John not having chosen it himself. | Counterevidence to a simple success narrative |
| Later choice | John said he could choose a global research, then reported that he had selected Unity Movements. Claude subsequently reported it in slot 0 at weight 3. | Player-reported selection and assistant-reported readback |
| Restore the trade-off | `p-980957` and `p-dbaf74` restored project weights to 2 and 1 after another approval. | The temporary diversion was explicitly revisited |

All historical numbers and proposal IDs in this table derive from the cleaned transcript extraction. Original line ranges, times and omissions are recorded with the evidence. The real session ran late September 14 Pacific into September 15. These decisions span several in-game dates. [Campaign evidence](../evidence/campaign-research.md)

## Trace from source to result

1. **Source.** A live research read identifies the leading faction and current allocations. A separate finance read describes capacity pressure.
2. **Tool.** MCP exposes these mechanics as named queries. The assistant connects them with John’s intended next technology.
3. **Interpretation.** Claude judges which race remains worth funding and identifies the private projects that would be delayed.
4. **Preview.** `propose_research_priority` stores parameters, a summary and the current slots. This preview records weights, rather than predicting the ultimate winner of the race.
5. **Decision.** John approves in chat. The recorded campaign executed approvals through ad hoc Python calls into the project, rather than consistently using the MCP approval tool.
6. **Action.** The Python executor calls `/research/priority`. The C# path checks the slot and weight and calls `SetResearchPriorityAction` through the game’s player controller.
7. **Evidence.** A subsequent live read is reported in the transcript. The original proposal database and a corresponding save diff were unavailable for this case. [Staging and execution](../source/tiassist/actions.py#L227) · [Native research action](../source/plugin/TIAssistBridge/Writes.cs#L221) · [Evidence limits](../evidence/campaign-research.md)

The useful signal was the contribution leader and remaining margin under the current allocation. Query count would not explain the decision. A future evaluation should compare whether that signal changed the plan, whether John understood the delayed projects, and whether the next observed state matched the approved plan.

## What an independent save added in an earlier case

The September 7 build log records John approving three mission assignments. One consumed 64 Influence with a quoted 49% success chance. A subsequent 10-Influence assignment was refused because only 9.90 remained. A third assignment with zero spend proceeded. The log then names `Resistsave00008`, whose independent save-reader result showed Influence changing from 71.4 to 9.9 and two councilors assigned. [Cleaned build-log evidence](../evidence/build-log.md)

This corroborates recorded **assignment state**. It does not establish that either mission later succeeded, and it does not independently verify the later research choice. The original save was excluded. The evidence available here is the contemporaneous build log’s report of that check.

## Limits that matter to the story

The rendered campaign transcript omits tool outputs and contains a compacted middle section. John’s approvals and reported UI choice are preserved, while the numerical readbacks are Claude’s statements. No explicit player rejection was recovered. Other campaign passages record investments performed under a standing rule without fresh per-action approval. The intended review workflow therefore coexisted with broader operator conventions. [Campaign evidence](../evidence/campaign-research.md) · [Approval boundaries](architecture.md#approval-and-outcome-boundaries)

John reported roughly two in-game years of use. The recovered notes show ongoing campaign play and incremental tool development, but provide no controlled comparison of playing strength or sustained decision quality.
