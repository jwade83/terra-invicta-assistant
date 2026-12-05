# Historical build-log evidence

Source document `docs/control-channel-plan.md`, tracked and recovered at original commit `3a12b745bdb0d906673e1e46324467670ecbe438`. The log is dated September 7, 2026. Its SHA-256 is listed in the source-document inventory. The original document was read locally during this presentation work. The excerpts below are summarized to retain the relevant evidence and omit operational setup instructions.

| Original lines | Recorded check | Interpretation |
| --- | --- | --- |
| 147–153 | BepInEx 5.4.23.5 under Proton Experimental, .NET SDK 8, plugin ping | Historical environment and a documented live bridge check |
| 168–175 | In-game tooltip versus mission odds, including numeric probability 0.005564 displayed as 0% | Recorded comparison with the game’s presentation |
| 220–222 | No-op research proposal approved on the second screen | Historical exercise of one panel approval path |
| 232–238 | Three chat-approved assignments, two executed and one refused for insufficient Influence | A recorded partial-failure sequence |
| 250–255 | Continue from main menu, preset applied and priorities restored, live state reads | Documented checks of specific operations at the early plugin version |
| 257–261 | `campaign_changes` on `Resistsave00008` showed Influence 71.4 to 9.9 and two assignments | A report of an independent saved-state check after approved writes |

The mission log describes a 64-Influence Control Nation assignment at 49%, an Advise assignment refused because only 9.90 Influence remained against a 10 cost, and a zero-spend Control Nation assignment at 4%. The resulting save evidence concerns assignments and resource expenditure. Later mission success is outside what these lines establish.

This is **source-verified historical documentation**. The presentation session did not reopen the game, fetch the save or repeat the Unity checks. Plugin versions 0.10.0 and 0.11.0 were committed later, and their use in a live campaign was not established by the reviewed notes. [Current source](../source/plugin/TIAssistBridge/Plugin.cs#L16) · [Verification boundary](verification.md)
