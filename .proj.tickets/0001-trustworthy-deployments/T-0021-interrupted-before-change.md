---
id: T-0021
title: "Interrupted before a service was touched: nothing changes"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0006, T-0018, T-0019]
---

## Context

Most of the time of a `deploy` or `switch` goes into installation and download, while the old service still
runs.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

When the SSH session ends during tool installation or download, the work ends within 60 seconds and every
running service keeps its process id. The same command then completes and continues the download. On Ctrl+C,
RISU says what happens on the Remote Host.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-22 (tool installation and download)
- [ ] AC-26
- [ ] AC-28 (after a real disconnect and Ctrl+C)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 5: 1, 9, 15.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D1** A running system package installation (not its download) may finish after the 60 seconds of AC-22,
  AC-31 and AC-66. The download is done first and can be interrupted. Until the installation ends, nothing
  else of the operation goes on, no service is started, the lock is held and other commands are refused with
  that reason. `stop` keeps its 180 seconds. The message of AC-25 still says to wait a minute; a rerun that
  comes too early is refused with the reason.

## 給使用者（zh-TW）

**這張票做什麼：** `deploy` 或 `switch` 還在安裝或下載時中斷，原本的服務完全不受影響。

**做完之後：** 下載途中按 Ctrl+C 或斷線，舊模型照常服務；重跑同一個指令會從中斷的地方接續。

**和 spec 不同、你已同意的地方：**

- 系統套件安裝到一半時會讓它做完，可以超過 60 秒；下載仍可中斷，期間其他指令會被拒絕並說明原因。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.
