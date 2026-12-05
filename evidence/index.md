# Evidence and provenance

Inventory date **December 4, 2026, Pacific time**. Recovery began with a bounded inventory on the original source machine, followed by an allowlisted file export. The archive passed integrity and path checks, and all 40 recovered file hashes matched its manifest. Twenty-eight selected source files are preserved unchanged in this package. The local transport checkpoint preserves request/reply IDs and received-file hashes, outside the GitHub package. [Source manifest](source-manifest.json)

## Claim labels

| Label | Meaning in this presentation |
| --- | --- |
| **Source-verified** | Present in inspected source or a recovered historical record. A record of a past test is identified as such. |
| **Test-verified** | Exercised during this presentation work, with a named fixture, result and limit. |
| **User-reported** | A statement by John, including his experience or an in-game UI action. |
| **Not verified** | The supporting artifact or runtime observation was unavailable. |

## Dated artifact inventory

| ID | Artifact and relative path/ref | Origin and date | What it supports | Sensitivity and disposition |
| --- | --- | --- | --- | --- |
| E01 | Python, C# and UI source at `3a12b745bdb0d906673e1e46324467670ecbe438` | Original Linux checkout, September 7–24 | Entry points, 48 tools, live routes, proposal semantics | Selected source exported and hashed, original git history excluded |
| E02 | `docs/control-channel-plan.md` | Tracked build log, September 7 | Historical live tests and named save check | Cleaned summary included in [build-log.md](build-log.md) |
| E03 | `docs/sessions/2026-09-15-campaign-play.md` | Tracked rendered Claude Code transcript | Player approvals, proposed allocations and reported research reads | Whole transcript excluded, [selected research evidence](campaign-research.md) |
| E04 | `docs/sessions/session-notes-2026-09-15.md` | Tracked operator summary | Campaign context, lessons and sign-off | Selected summary only |
| E05 | `docs/sessions/session-notes-2026-09-18.md` | Tracked landscape/design notes | Batching, playbook, route registry, capability/authentication ideas | [Idea provenance](original-ideas.md) |
| E06 | `docs/sessions/session-notes-2026-10-09.md` | Untracked later note | First-party game follow-up and future directions | Selective summary, outside the source commit |
| E07 | `docs/decisions.md`, `docs/control-channel-research.md`, porting guide, Qud marginalia | Original design documents | Precedents and ideas, rather than proof of implementations | Source-document hashes and selected summaries retained |
| E08 | Public design discussion #23 | John’s account, September 17 Pacific / September 18 UTC | Published description and requested improvements | Linked, whole post not reproduced |
| E09 | Discussion comment `20148403` | Liam Wilkinson, December 4 | Feedback on batching, probes and portability | Linked and summarized |
| E10 | Discussion #32 and Liam’s essay | Separate comparison work | Evaluation context | Linked, no project-performance inference |
| E11 | Official technology wiki | Read December 4 | Shared global research and private faction-project mechanics | Linked |
| E12 | `examples/synthetic-save.json`, `scripts/verify_offline.py` | Created for this presentation, December 4 | Reproducible code checks using artificial data | Included, without campaign data |

[Source-document inventory](source-documents.json) · [John’s post](https://github.com/lmwilki/civ6-mcp/discussions/23) · [Liam’s reply](https://github.com/lmwilki/civ6-mcp/discussions/23#discussioncomment-20148403) · [Comparison pilot](https://github.com/lmwilki/civ6-mcp/discussions/32) · [Essay](https://www.lwilko.com/blog/i-gave-an-ai-a-civilization#the-wrong-benchmark) · [Technology](https://wiki.hoodedhorse.com/Terra_Invicta/Technology)

## Chronology and identity

The recovered source has no configured remote. Its first reachable commit, `1302772`, introduces the saved-state assistant and command-channel research on September 7. That evening’s bridge and action work follows in `188ebc1`, `66f4484`, `e9ee74c` and `4a84fd0`. September 10–13 adds live finance, research, diplomacy, picker and mission-related capabilities. Campaign records enter in `5dd6eff`. The September design survey is `58764d6`, followed by module construction `290b2d7` and upgrades at the recovered HEAD. [Milestone data](chronology.json)

A narrow search of Mac development/work directories, git remotes, stored Codex histories and project-matching Claude directories found no later Terra Invicta checkout. Some unrelated records mention the game title. The authenticated owner listing on GitHub also showed no project match. Those bounded searches leave undiscovered copies possible. The evidence supports a Claude Code-developed Linux project and a later Mac Codex presentation operation, without establishing a replacement implementation.

The design record credits Stellaris Companion with snapshot/diff and MCP relay ideas and compares the native-action approach with civ6-mcp. It also surveys other game-agent approaches. No copied third-party code attribution was found in the reviewed application source. That inspection is narrower than a full legal provenance audit. [Precedents](original-ideas.md) · [Rights](../RIGHTS.md)

## Recovery limits

The worker could inspect the project and its lane workspace. The original proposal/snapshot databases, raw Claude session records and referenced screenshots were outside its read scope. Screenshot names and session identifiers found in the docs are leads, rather than verified files. No image of the research choice was recovered. The two diagrams are source reconstructions, clearly labeled as such.

The source revision is newer than the primary campaign case. It verifies the later implementation’s shape. The historical transcript establishes the reported September sequence, and the build log records earlier live checks. The synthetic checks establish a small set of current source behaviors. These evidence types have different limits. [Verification](verification.md)
