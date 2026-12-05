# From a number to a decision

*A five-screen walkthrough. Diagrams reconstruct the inspected source. They are not game screenshots.*

## 1 · The player wants a choice

John wants the Resistance to choose Unity Movements next. Global technologies are shared, but the largest contributor chooses the next subject. Private faction projects compete for the same research income. A progress bar alone does not explain which allocation serves that aim. [Mechanics and case](case-study.md)

---

## 2 · The assistant connects the relevant state

The MCP read combines the current global race, leading faction, contributions, weights and project slots. A finance query supplies the separate capacity concern. The inspected revision has 48 tools, with distinct saved-state and live-state paths.

![Source reconstruction of the two observation paths](../diagrams/architecture.drawio.png)

[Tool matrix](capabilities.md) · [Architecture](architecture.md)

---

## 3 · A proposal makes the trade-off explicit

The campaign record shows Claude proposing to pause faction projects temporarily and concentrate research. John approves in chat. The first attempt loses the pick. A later transcript records John getting a new choice and selecting Unity Movements himself. Project weights are then restored. This is a reconstruction from preserved dialogue and reported readbacks. [Cleaned evidence](../evidence/campaign-research.md)

---

## 4 · An action receipt needs a state check

The software stores proposal statuses, but approval is a local operator convention and a timeout can conceal an applied change. An earlier build log records two assignments and one game refusal. Its separate save check corroborates the assignments and resource change. That check provides stronger resulting-state evidence than narration alone.

![Reconstructed status and failure paths](../diagrams/approval-failures.drawio.png)

[Approval boundary](architecture.md#approval-and-outcome-boundaries) · [Independent save example](../evidence/build-log.md)

---

## 5 · Evaluate the bounded decision

The next evaluation should identify the signal that changed the plan, distinguish what John approved from what the game did, and reconcile the next observed state. Source inspection and synthetic tests establish the present behavior. Phase approval, a unified report, fresh capability checks and a plan/action ledger remain roadmap work. [Run the safe fixture](reproduce.md) · [Acceptance criteria](roadmap.md)
