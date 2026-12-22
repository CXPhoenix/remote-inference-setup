---
id: T-0007
title: "RISU recognises its own processes and refuses foreign ones"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0005]
---

## Context

RISU stops processes, and sends keys to ports. Both require certainty about whose process it is.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

A foreign process on either port makes `deploy`, `switch`, `restart` and `verify` exit 1 and name it, with
nothing changed. A process id that now belongs to another process counts as not running and is never
signalled. Before each request that carries a key, RISU has checked who listens on the port.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-38
- [ ] AC-39
- [ ] AC-47
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 2: 2, 3; section 7: 1, 2, 3, 8;
section 8: 10.

### Settled in this ticket

These fill gaps of the spec.

- One implementation serves both engine families.
- The child processes of a v0.1.0 vLLM supervisor whose own record matches are RISU processes.
- The mark names the engine family, and counts only within the PID namespace of the script that looks. Check
  on real vLLM during AC-56 that its worker processes keep the mark.
- A child process whose parent is gone stays a RISU process.
- A process record that cannot be read counts as absent.
- A process counts as running until its last thread has ended, also when it was already ending before the
  command started.
- The functions of T-0001 that recognise a process by id and start time are the starting point. The test of
  T-0001 that writes a process record directly changes with the record's format.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 RISU 確實分辨哪些程序是自己啟動的，哪些不是。

**做完之後：** 連接埠被別的程式占用時，RISU 會拒絕並指出是誰；不會誤停別人的程序，也不會把 Key 送給它。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges after T-0006.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last 2 items under "Settled in this ticket". No criterion and no dependency changed.
