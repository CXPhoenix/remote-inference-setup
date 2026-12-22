---
id: T-0024
title: "`stop` wins over a running operation"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0022]
---

## Context

The Operator can always take the service down.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

`stop` during a `deploy`, `switch` or `restart` of the same engine family, also during a return, ends with
all services stopped within 180 seconds, and the interrupted operation starts nothing afterwards.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-31
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 6: 8, 9, 10, 11, 12, 13, 14,
15.

### Settled in this ticket

These fill gaps of the spec.

- A stop request belongs to one operation and never affects a later one. Tests cover an operation that has
  just begun and one that is just ending.
- Before the settings are saved, the stop request takes precedence over AC-23.
- Removes the interim refusal of T-0005.
- Tests include a `stop` while a `restart` replaces the process.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D1** A running system package installation (not its download) may finish after the 60 seconds of AC-22,
  AC-31 and AC-66. The download is done first and can be interrupted. Until the installation ends, nothing
  else of the operation goes on, no service is started, the lock is held and other commands are refused with
  that reason. `stop` keeps its 180 seconds. The message of AC-25 still says to wait a minute; a rerun that
  comes too early is refused with the reason.

## 給使用者（zh-TW）

**這張票做什麼：** 不論正在部署、載入或退回，`risu stop` 都能讓服務停下來。

**做完之後：** `stop` 成功後，被中斷的操作不會再把服務啟動起來。

**和 spec 不同、你已同意的地方：**

- 系統套件安裝到一半時會讓它做完，可以超過 60 秒；下載仍可中斷，期間其他指令會被拒絕並說明原因。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last item under "Settled in this ticket". No criterion and no dependency changed.
