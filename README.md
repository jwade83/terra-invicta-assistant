# Terra Invicta assistant

**A second screen that brings Terra Invicta’s saved state and live mechanics into Claude Code so the player can examine a decision, review a proposal and inspect what followed.**

Coming from the civ6-mcp discussion? **[Start with the response to Liam’s December 4 reply](docs/civ6-mcp-response.md)**. It maps his four points to the existing implementation and shows the current proposal, diff and alert formats for comparison.

John wanted the right to choose the next global technology. The Resistance was spending research across several goals, while another faction held the lead that determined who would make that choice. Claude combined the live contribution ledger, research weights and faction projects, then proposed temporarily pausing projects to concentrate research. John approved in chat. The first attempt lost the pick. A later transcript records John winning a choice, selecting **Unity Movements** in the game UI and restoring project funding. [Decision and evidence limits](docs/case-study.md)

That is the premise of this project. The interface exposes mechanics. The assistant helps interpret which changes matter together, given the player’s intent and uncertainty. John’s decisions remain part of the record. The recovered implementation supports that workflow through staged proposals, with important limits to how approval and outcomes are enforced. [Approval boundaries](docs/architecture.md#approval-and-outcome-boundaries)

![The saved-state and live-state paths converge on a reviewed proposal](diagrams/architecture.drawio.png)

## A crisis with several interpretations

Terra Invicta places competing human factions in an unfolding alien crisis. They compete through institutions, research, political influence and space infrastructure. A **control point** is a faction’s foothold in a nation’s institutions. A **global technology** is shared research. A **faction project** applies knowledge for that faction. The same development can advance one objective while consuming resources needed elsewhere. The research case below turns that tension into a decision a new reader can follow. [Research mechanics](https://wiki.hoodedhorse.com/Terra_Invicta/Technology) · [Case study](docs/case-study.md)

John’s comparison with *Leave the World Behind* is an analogy about institutions interpreting disruption through different incentives and levers. This project explores those interactions inside a game.

## What was recovered

| Layer | What exists | Verification |
| --- | --- | --- |
| Saved-state view | Gzip/JSON reader, digest, SQLite snapshots and save diffs | Source inspected and synthetic pipeline exercised |
| Live-state view | BepInEx/Unity main-thread HTTP bridge for odds, costs, finance and research | Source inspected, historical play notes recovered |
| Claude Code interface | 48 registered MCP tools over stdio | Counted from source syntax |
| Proposal workflow | SQLite records, preview callbacks, approve/reject and execution receipts | Source inspected and offline stub checks run |
| Campaign experience | Approximately two in-game years, reported by John | Historical report, without an independent campaign audit |

The source snapshot is tied to original commit **`3a12b745bdb0d906673e1e46324467670ecbe438`**, September 24, 2026. This presentation preserves 28 selected source files byte for byte. Its Git history begins with the cleaned package. The original repository contained build outputs and personal records that stay outside this package. [Provenance](evidence/index.md) · [Source hashes](evidence/source-manifest.json)

## Read the project

| If you have… | Start here |
| --- | --- |
| Liam’s reply to Discussion #23 | [Current formats and comparison questions](docs/civ6-mcp-response.md) |
| Two minutes | [Five-screen walkthrough](docs/walkthrough.md) |
| A question about the actual decision | [Research case and independent mission-save example](docs/case-study.md) |
| An engineering question | [Architecture, approval and failure modes](docs/architecture.md) |
| A tool integration question | [Complete 48-tool matrix](docs/capabilities.md) |
| A local checkout | [Safe reproduction and build limits](docs/reproduce.md) |
| An idea for the next version | [Prioritized roadmap with provenance and acceptance tests](docs/roadmap.md) |
| A claim to check | [Evidence index](evidence/index.md) · [Verification record](evidence/verification.md) |

## Try the offline check

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/verify_offline.py
```

The check uses a synthetic save, temporary SQLite stores and a synthetic bridge. It blocks network connections before importing project modules. It exercises parsing, diffs, snapshot isolation, staging, rejection and sequential approval. It also demonstrates three existing gaps — stale previews remain approvable, unavailable previews remain approvable, and a lost response can produce a failed record after a simulated state change. [Results](evidence/offline-results.json)

## Compare with civ6-mcp

Liam’s December 4 reply invited a comparison of the formats each project uses. The response page presents the Terra Invicta proposal record, its game-specific previews, the existing save diff and ranked alerts. It identifies the phase report and playbook as future directions. This gives the discussion a concrete source-backed starting point. [Response and formats](docs/civ6-mcp-response.md) · [Original discussion](https://github.com/lmwilki/civ6-mcp/discussions/23#discussioncomment-20148403)

Original ideas, Liam’s feedback and suggestions from verification are recorded separately in the [roadmap](docs/roadmap.md).

Terra Invicta is by Pavonis Interactive. The project has no recovered license grant. Game binaries, templates, assets, raw saves and bundled font binaries are excluded. [Rights and provenance](RIGHTS.md)
