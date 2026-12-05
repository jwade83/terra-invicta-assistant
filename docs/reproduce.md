# Reproduce the checks safely

The quickest reproducible entry point uses standard-library Python and a fully synthetic fixture. It exercises recovered code without a game installation, MCP client, model account or network connection.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/verify_offline.py
```

Run from the repository root. The script creates disposable databases in a temporary directory, blocks socket connections before project imports, and exits with an error if a check fails. JSON output includes the observed gaps. The bundled save is synthetic data in the reader’s expected object/reference shape. The bridge is a Python stub. [Script](../scripts/verify_offline.py) · [Fixture](../examples/synthetic-save.json) · [Recorded run](../evidence/verification.md)

## Versions and what was checked

| Component | Recovered value | Verification boundary |
| --- | --- | --- |
| Python package | `tiassist` 0.1.0 | Source constant |
| Original Python | 3.12.3 | Peer inspected the existing virtualenv metadata |
| MCP | 2.2.0 installed, requirement `mcp>=2.2` | Peer inspected package metadata, no new installation |
| Anthropic SDK | 1.4.0 installed, requirement `anthropic>=1.4` | Optional briefing backend, metadata inspected |
| Plugin | 0.11.0, .NET Framework 4.7.2, C# 9 | Source and project file |
| Reference assemblies | `Microsoft.NETFramework.ReferenceAssemblies.net472` 1.0.3 | Project package reference |
| BepInEx | 5.4.23.5, Mono x64 | September build log, current installation untested |
| .NET SDK | 8.0 | September build log, exact current SDK untested |
| Game | 1.0.53a/b in the notes | Historical compatibility, newer builds untested |

[Python requirements](../source/requirements.txt) · [Package version](../source/tiassist/__init__.py) · [C# project](../source/plugin/TIAssistBridge/TIAssistBridge.csproj) · [Build provenance](../evidence/build-log.md)

The original requirements are lower bounds, rather than a lockfile. Reproducing the historical environment requires checking SDK/API compatibility. The offline script bypasses the MCP SDK and optional model backends, so its passing result leaves those integrations untested.

## Original entry points

From `source/`, `python -m tiassist` dispatches `digest`, `changes`, `alerts`, `history`, `watch`, `brief`, `doctor` and `mcp`. The launcher expects a Linux virtualenv at `source/.venv` and uses GNU `readlink -f`. On another platform, use the interpreter directly. The historical MCP entry is `python -m tiassist mcp`, which starts `MCPServer` over stdio. [CLI](../source/tiassist/__main__.py#L205) · [Launcher](../source/tiassist.sh) · [MCP entry](../source/tiassist/mcp_server.py#L378)

`digest` reads the newest local save. `changes` compares it with an earlier snapshot. `watch` records snapshots, serves the second screen and can call a configured model backend. Its default bind is `0.0.0.0:8099`. `alerts --send` can send notifications. Use the synthetic verifier for inspection without those operational effects. Actual campaign use requires reviewing local configuration and approval exposure. [Configuration defaults](../source/tiassist/config.py) · [Web routes](../source/tiassist/server.py)

The save and template paths are discovered from Steam/Proton or supplied locally. Game templates and localization are player-provided dependencies. The source snapshot omits font binaries, so the second screen uses fallback fonts if those files are absent.

## A build is also a deployment in the original project

The C# project has a `Deploy` target after `Build`, which copies the DLL into `$(GameDir)/BepInEx/plugins`. Running an ordinary build against the live installation changes that installation. This presentation’s verification stops before that operation. [Deploy target](../source/plugin/TIAssistBridge/TIAssistBridge.csproj#L28)

For a future compile-only check, copy the four plugin source/project files into a disposable directory, remove the `Deploy` target **in that disposable project**, and set `GameDir` to an existing licensed installation for read-only assembly references. Confirm the target is absent before invoking `dotnet build`. The original project references BepInEx, Harmony, Unity, Newtonsoft.Json and the game assembly by local path. Neither those binaries nor a compatible installation are part of this package.

The existing plugin and save reader have different portability requirements. The offline Python path can be inspected on this Mac. The original live bridge was developed for Terra Invicta under Proton on Linux, and a modern Mac runtime has not been validated.

## Acceptance checks for a later live session

Use a separately approved disposable campaign copy. Record game build, ruleset/save fingerprint and tool capabilities. Keep intended actions, approved actions, bridge receipts and observed state as separate fields. A rejected proposal must issue zero writes. A proposal whose campaign, capabilities, price or target changed must stop for review. End with a fresh live read and an independent save diff. These are future acceptance criteria, including behavior the recovered implementation currently lacks. [Roadmap](roadmap.md)
