# Roadmap with origins and acceptance criteria

This roadmap proposes future work. The presentation operation changes documentation and packaging, while preserving the selected application source. Each item identifies where the idea came from and the evidence needed before claiming it works.

## John’s documented ideas

| Priority | Idea and original basis | Acceptance criterion |
| --- | --- | --- |
| P1 | **Approve a phase as a group.** September 18 notes and the public post identify the friction of many fine-grained proposals. | One bounded phase displays every intended action, aggregate resource exposure, ordering and partial-failure policy. John approves that exact group. No hidden action enters the group afterward. |
| P1 | **Short playbook and narration.** Standing rules and pitfalls were scattered. The public post wanted a concise account of what matters. | Given a recorded position and explicit intent, the brief names the changed signal, uncertainty and next decision. A reviewer can trace each observation to a tool/source without rereading a full-state dump. |
| P1 | **Before/after phase report.** The existing save diff is a separate operation. | A completed bounded phase links the starting snapshot, approved actions, receipts and ending snapshot. It distinguishes assignments from mission outcomes and marks unresolved actions. |
| P1 | **Plan-versus-action ledger.** John proposed comparing plans made with actions taken. | Each planned step resolves to approved, rejected, executed with corroboration, superseded or unresolved. An unexecuted plan cannot appear as completed merely because the model narrated it. |
| P2 | **Fill live read gaps and reduce route duplication.** Notes call for live date/phase/nation/abandonment reads and one registry for repeated route definitions. | The capability inventory shows each supported route’s source, input, read/write effect and availability. Generated interfaces agree on names and payloads. |
| P2 | **Capability negotiation and authenticated bridge access.** Original notes considered GABP/Lib.GAB, including the existing lack of bridge authentication. | Evaluate the existing protocol against requirements before adopting it. Demonstrate denied execution for a caller without the required capability and identify the authorized local approver. |
| P3 | **Porting and memory across runs.** Qud Marginalia, a Six Ages 2 guide, RimWorld exploration and an October first-party-game follow-up are documented directions. | Start with one read-only port and a spoiler policy. Distinguish a coaching aid from an executor and preserve consent before introducing action capability. |

These are summarized from selected original notes and design documents, with exact relative source references in the provenance record. The earlier snapshot-writing-plugin idea predates the live bridge, so its original motivation should be reconsidered in light of the bridge already built. [Original-idea record](../evidence/original-ideas.md) · [John’s public design post](https://github.com/lmwilki/civ6-mcp/discussions/23)

## Liam Wilkinson’s December 4 feedback

Liam suggested grouping tools around a human screen or task, with approval covering a turn. He recommended checking capability on each call because loading a save can change the available APIs. He also identified the turn report and playbook as promising shared shapes, while noting that previews depend on each game’s semantics. These are design comments. No cross-project implementation or endorsement is established. [Direct feedback](https://github.com/lmwilki/civ6-mcp/discussions/23#discussioncomment-20148403)

| Priority | Follow-through | Acceptance criterion |
| --- | --- | --- |
| P1 | **Per-call capability checks** | Switch to a save/ruleset lacking a capability. The attempted action returns an explicit unavailable result before dispatch and invalidates any incompatible pending proposal. |
| P1 | **Prioritized events in a turn report** | Present the same bounded position with and without a relevant alert. Record whether the alert changed the plan, why John accepted the change, and what the next state shows. More queries alone do not meet the criterion. |
| P2 | **Portable report and playbook shapes** | Express intent, evidence freshness, alternatives, approval and observed outcome in a game-independent envelope. Keep odds, prices, targeting, timing and action legality in a game-specific payload. |

## New suggestions from this verification

| Priority | Gap and suggested change | Acceptance criterion |
| --- | --- | --- |
| P0 | **Separate approver authority from model access.** The present MCP tool can approve its own proposals. | A model-only client can stage and read but cannot execute without an independently recorded player decision for the exact proposal contents. |
| P0 | **Bind approval to fresh state.** Previews have no expiry or campaign fingerprint. | Change the campaign, target, price or allocation between preview and approval. The pending proposal issues zero writes and requests a renewed decision. The current offline test demonstrates this criterion is unmet. |
| P0 | **Atomic execution claim and uncertain-outcome handling.** Sequential checks leave a concurrency window, and timeouts do not establish nonexecution. | Two concurrent approval calls produce at most one dispatch. Simulate response loss after application. The record becomes unresolved until a targeted reread reconciles it, and a retry does not duplicate the action. |
| P1 | **Interpret receipt semantics.** A successful HTTP exchange can describe a pending or unapplied action. | Fixtures for applied, queued, refused, partially applied and uncertain outcomes produce distinct ledger states, corroborated where possible by subsequent state. |
| P1 | **Preserve the decision evidence while minimizing export.** The research case lacks raw readback and a paired save. | Export a small structured decision record with source hashes and selected derived observations. Keep the original campaign data local. A reviewer can reconstruct why the decision changed. |

The current code and synthetic checks support the gap statements, while the changes in this section remain proposals. [Approval analysis](architecture.md#approval-and-outcome-boundaries) · [Offline results](../evidence/offline-results.json)

## What the comparison work can establish

The civ6-mcp comparison pilot reports one game per arm and explicitly limits causal interpretation. It examines an overdue-check gate. It is not a test of this Terra Invicta project. Liam’s essay explains the distinction between recalling facts and sustaining decisions, which motivates evaluating a bounded plan and its consequences here. Neither source establishes that this project improves player performance. [Pilot](https://github.com/lmwilki/civ6-mcp/discussions/32) · [Essay](https://www.lwilko.com/blog/i-gave-an-ai-a-civilization#the-wrong-benchmark)
