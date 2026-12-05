# Cleaned research decision evidence

**Record class** — historical rendered transcript and operator notes, selectively extracted on December 4, 2026 by the enrolled source-machine worker. The complete transcript remains local. Original source commit `3a12b745bdb0d906673e1e46324467670ecbe438` includes the tracked records.

**Original relative sources**

- `docs/sessions/2026-09-15-campaign-play.md`, 5,644 lines
- `docs/sessions/session-notes-2026-09-15.md`

The transcript’s opening states that tool output and model reasoning are omitted and that a middle section was compacted. A tool-call label confirms that a call was recorded, while the following assistant prose supplies its reported result. These excerpts preserve that distinction.

| Original lines | UTC time on September 15 | Cleaned content and attribution |
| --- | --- | --- |
| 4458–4473 | 07:10 | Claude reported the Protectorate had led the previous tech and chosen Biotechnology. Another faction led Kinetics by 544 points to the Resistance’s 315. It proposed `p-60c0ee`, Biotechnology slot 0 to weight 3, and `p-507a76`, Kinetics slot 2 to 0. |
| 4497–4499 | 07:18 | John approved the pending group in chat. The original sentence also referred to a nation-control proposal, omitted here because the case concerns research. |
| 4501–4515 | 07:18 | A recorded Bash/Python call approved nine proposals. A `research_options` call followed. Claude reported Biotechnology at weight 3 and Kinetics at 0, with a revised finish estimate. |
| 4562–4571 | 07:26 | Claude reported Biotechnology at 794/1,500, only 141 contributed by the Resistance, and the Protectorate still leading. Proposed `p-866be8` and `p-1643f2` paused faction slots 3 and 4. Its projected research concentration was about 812 per month. |
| 4594–4608 | 07:26–07:27 | John said “approve all.” A Python approval call followed. Claude reported new weights, including the paused National Research Oversight project. |
| 4760–4770 | 07:42 | Claude reported Biotechnology finished on in-game August 12 and the slot advanced to Space Agriculture. It inferred the pick was lost unless John had made that selection himself. |
| 4873–4902 | About 07:50 | John said “i get to choose a global research” and later “picked unity movements, check in. how much weight?” Claude reported Unity Movements in slot 0 at weight 3. |
| 4919–4946 | Through about 07:52 | `p-980957` and `p-dbaf74` restored project weights to 2 and 1. John said “approve all,” and Claude reported the restored projects and completion estimates. |
| 5493, notes 29–33 | Later sign-off | Claude reported the Resistance leading Unity Movements, with 763 of the 1,242 accumulated points attributed to it. Notes place sign-off at in-game November 16, 2029. |

The real session was late September 14 Pacific. The research sequence spans in-game July to approximately September 2029. November is the later sign-off date. The exact selection date is inferred from the transcript’s nearby estimates.

## What this record leaves open

The original proposal and snapshot databases were outside worker scope. Proposal IDs and statuses therefore remain unverified against their stored records. No paired save is named for this research choice. No screenshot of this choice was recovered. No explicit player rejection was found in the reviewed turns. Rejections elsewhere were assistant-initiated. The model used direct Python approval calls, and the same stretch records investments executed under a standing rule without fresh per-action approval. The source does not authenticate a human decision independently.

The selection prompt itself was handled by John in the game UI. The transcript explicitly says the bridge could not answer that prompt. A model recommendation to select a global technology is therefore advisory at this revision. [Worked interpretation](../docs/case-study.md) · [Actual tool surface](../docs/capabilities.md)
