---
id: T-0006
title: "An interrupted `prepare` can simply be run again"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0005]
---

## Context

RISU tells the Operator to run `risu prepare` again after an interruption, so that has to work.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

When the SSH session of a `prepare` ends, its work ends within 60 seconds and other commands are no longer
refused because of it. The same `prepare`, including `--from-source`, then completes without manual
cleaning.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-66
- [ ] AC-25 (`prepare`)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 5: 10, 16.

### Settled in this ticket

These fill gaps of the spec.

- How a script notices that its SSH session has ended, and ends its child processes. The deployment scripts
  use the same means in T-0021 to T-0023.
- A test shows that the output of `prepare` contains no API Key and no internal key.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D1** A running system package installation (not its download) may finish after the 60 seconds of AC-22,
  AC-31 and AC-66. The download is done first and can be interrupted. Until the installation ends, nothing
  else of the operation goes on, no service is started, the lock is held and other commands are refused with
  that reason. `stop` keeps its 180 seconds. The message of AC-25 still says to wait a minute; a rerun that
  comes too early is refused with the reason.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 `risu prepare` 中斷後會自己收尾，再執行一次就能完成。

**做完之後：** 安裝引擎途中斷線，60 秒內就會結束；重跑同一個指令即可，不必到主機上刪檔案。

**和 spec 不同、你已同意的地方：**

- 系統套件安裝到一半時會讓它做完，可以超過 60 秒；下載仍可中斷，期間其他指令會被拒絕並說明原因。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges before T-0007, which also changes how processes are recognised and ended.

### 2026-12-23 — additions after T-0002

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0002: the last
item under "Settled in this ticket". No criterion and no dependency changed.
