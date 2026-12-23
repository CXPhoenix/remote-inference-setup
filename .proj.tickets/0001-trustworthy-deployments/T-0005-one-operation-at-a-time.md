---
id: T-0005
title: "One operation at a time per Remote Host"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0004]
---

## Context

RISU must know which operation runs, and later whether one was left unfinished.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

While an operation or a `prepare` runs, for either engine family, the other changing commands, `verify` and
`key` are refused and told what is running since when. `status` reports the operation in progress.
`preflight` and `tunnel` still work.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-33
- [ ] AC-34 (*operation in progress*)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 51; section 6: 1, 2, 3, 5,
6.

### Settled in this ticket

These fill gaps of the spec.

- One record holds the running operation, its engine family, its earlier state and its outcome. Each
  operation fills it in; T-0026 displays it.
- One format in which scripts report facts; the CLI writes the message.
- Losing the output channel never stops an operation.
- `stop` and `status` work without a locking tool; the refused commands say what is missing.
- `status` names a running `prepare` without calling it an operation.
- An operation also takes the locks that v0.1.0 used, which holds off the v0.1.0 commands that take a lock.
- Until T-0024, `stop` during a running operation is refused. Nothing is released from `main` before the
  epic is complete.
- The v0.1.0 fixture gains a way to hold an operation of v0.1.0 in progress, for the last part of AC-33.
- The message format says which text goes to stdout and which to stderr, for every command and both
  families.
- A `stop` next to a deployment in progress does not remove the copy of the key that the engine is about to read.

## 給使用者（zh-TW）

**這張票做什麼：** 讓同一台主機同時只能進行一個操作，並記下正在做什麼。

**做完之後：** 第二個指令會被拒絕，並說明是哪個操作、從何時開始；`status` 會顯示操作進行中。在 T-0024 完成前，操作進行中的 `stop` 會先被拒絕。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last 2 items under "Settled in this ticket". No criterion and no dependency changed.

### 2026-12-23 — additions after T-0002

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0002: the last
item under "Settled in this ticket". No criterion and no dependency changed.
