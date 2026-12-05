# Original ideas and external precedents

These summaries retain the provenance of ideas without publishing full session or memory records. Paths below are relative to the original checkout. Tracked document hashes appear in the source-document inventory.

| Original source | Lines | Idea or observation |
| --- | --- | --- |
| `docs/decisions.md` | 47, 78 | Snapshot diffing and an MCP relay were explicitly credited as design ideas from Stellaris Companion. |
| `docs/control-channel-research.md` | 35–46 | civ6-mcp provided a comparison for passing actions through the engine’s own rules. The Terra Invicta bridge chose BepInEx/HTTP and Unity’s main thread. This establishes a design precedent, without establishing a code fork. |
| `docs/sessions/session-notes-2026-09-18.md` | 22–30 | Repeating an action across several files was costly. Proposed a route registry, better live reads and batch approval. |
| Same September 18 notes | 34–37 | Wanted an integrated before/after report, narration and a playbook, while discussing CivBench findings. |
| Same September 18 notes | 26, 30, 54–56, 73 | Considered GABP/Lib.GAB for tokens, capability negotiation and discovery. Adoption was an idea. |
| Same September 18 notes | 62–74 | Memory across runs, sharing cleanup, licensing and exploration of other games were open directions. |
| `docs/caves-of-qud-marginalia.md` | 1–10, 81 | Proposed a spoiler-gated chronicler, coach, proposals and memorials across runs. |
| `docs/game-assistant-porting-guide.md` | Whole design guide | A guide for applying the pattern to Six Ages 2, rather than evidence that such a port was built. |
| `docs/sessions/session-notes-2026-10-09.md` | 54–56 | Suggested checking the proposal pattern against a first-party MCP game. This note is untracked and outside the recovered source commit. |
| Original `README.md` | 256–263 | An earlier idea for a snapshot-writing plugin. The later live bridge changes the context of that proposal. |

The September public discussion independently records the desired phase report, playbook, narration, batching and plan/action ledger. Liam’s December reply arrived later and supplies feedback, leaving the original ideas’ chronology intact. [Public post](https://github.com/lmwilki/civ6-mcp/discussions/23) · [Later feedback](https://github.com/lmwilki/civ6-mcp/discussions/23#discussioncomment-20148403)

Preview and approval need game-specific semantics because an operation may assign a mission, spend immediately, queue construction, await another faction’s consent or prompt the player in the UI. Reports and playbooks can share a more general structure around intent, evidence, uncertainty and observed consequences. That portability judgment is a design inference, supported by the differences visible in the source and Liam’s reply. [Action catalogue](../source/tiassist/actions.py) · [Roadmap](../docs/roadmap.md)
