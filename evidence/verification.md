# Verification record

Prepared December 4, 2026. Source verification refers to original commit `3a12b745bdb0d906673e1e46324467670ecbe438`. Safe code checks ran on this Mac with **Python 3.12.4, macOS arm64**, using temporary files and a synthetic bridge.

## Checks performed

| Check | Result | Evidence and limit |
| --- | --- | --- |
| Source export | Passed | ZIP integrity and path traversal/symlink checks, then all 40 recovered SHA-256 values checked locally against the export manifest |
| Outbound source | Passed | 28 selected files match their recorded original hashes, with no edits to the application source |
| Tool inventory | Passed | Python AST identifies 48 registrations, including 18 staging tools and 19 live reads |
| Synthetic saved-state path | Passed | Gzip decode, reference indexing, extraction and Markdown digest |
| Synthetic diff | Passed | Resource change of -5 Influence rendered from two artificial states |
| Snapshot handling | Passed | Duplicate save ignored, previous snapshot selected, separate campaign isolated and earlier-state comparison flagged |
| Staging | Passed | Pending proposal stored with preview and zero simulated writes |
| Rejected proposal | Passed | A later approval raises `ValueError`, with zero simulated writes |
| Sequential duplicate approval | Passed | One simulated write and a second approval refused |
| Stale preview | Gap demonstrated | Stub state changed after staging, and approval still executed |
| Preview error | Gap demonstrated | A failed preview was stored and remained approvable |
| Response lost after application | Gap demonstrated | Stub changed state, raised an exception, and the store recorded `failed` |
| Diagrams | Rendered and visually inspected | Two native draw.io files with PNG previews, showing source reconstruction |

[Reproduction script](../scripts/verify_offline.py) · [Machine-readable results](offline-results.json) · [Source manifest](source-manifest.json) · [Tool matrix](../docs/capabilities.md)

The script blocks network connections before importing application modules. Its proposal actions call only a synthetic bridge. Original campaign files and databases are absent from its inputs.

## Claims that remain outside these checks

No Unity/BepInEx runtime or original game build was started during this work. The C# build was not run because it depends on local game assemblies and its original build target deploys into the game installation. MCP registration was inspected syntactically, without an SDK session. Concurrent approval behavior, live UI authentication, game-method compatibility and performance were not exercised.

The research case is supported by a rendered transcript and selected notes. Raw tool outputs, original proposal rows and a paired save were unavailable. An earlier log reports a named independent save check, with the original save excluded. Those historical records are source-verified documents, and the synthetic tests have their own narrower scope.

The stale-proposal acceptance criterion is deliberately reported as unmet. The offline verifier succeeds when it reproduces that existing gap. A green script result therefore describes accurate observation of the recovered code, rather than completion of the roadmap behavior. [Acceptance criteria](../docs/roadmap.md)
