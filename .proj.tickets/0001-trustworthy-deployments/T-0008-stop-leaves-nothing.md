---
id: T-0008
title: "`stop` leaves nothing behind"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0007]
---

## Context

Success of `stop` must mean that the service is down.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

`stop` exits 0 only when no service process remains and both ports are free of them. It keeps models, saved
settings and the API Key, ends unwilling processes by force, stops leftover services, and leaves a running
`prepare` alone.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-29
- [ ] AC-30 (`stop`)
- [ ] AC-32 (leftover services)
- [ ] AC-58 (`stop`)
- [ ] AC-61
- [ ] AC-62 (`stop` with leftover services)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 45, 46, 47, 48, 49; section
6: 16; section 7: 6, 7.

### Settled in this ticket

These fill gaps of the spec.

- The case "still exists after being ended by force" is produced through the remote script seam. If that
  proves impossible, the coverage report says so and the user decides.
- After ending a process by force, the command waits until it is gone, up to the 10 seconds of AC-30.
- The time a vLLM supervisor gives its child processes is brought in line with AC-30.
- While `stop` waits, it says so.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 `risu stop` 成功就代表服務真的全部停了。

**做完之後：** 不肯結束的程序會被強制結束；殘留的服務也停得掉；模型、設定和 Key 都會保留。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last 3 items under "Settled in this ticket". No criterion and no dependency changed.
