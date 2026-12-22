---
id: T-0022
title: "Interrupted after a service was touched: the earlier state comes back"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0021]
---

## Context

After the old service was stopped, a lost connection must not leave half a Deployment.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

When the SSH session ends while old services stop, the engine loads, the Gateway starts or checks run, the
Remote Host returns to its earlier state by itself. Once all checks have passed, the new Deployment stays.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-22 (the other phases)
- [ ] AC-23 (disconnected)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 5: 2, 3, 4, 5, 7, 8.

### Settled in this ticket

These fill gaps of the spec.

- "The return begins" means that the operation no longer advances and has asked the services it started to
  stop.

## 給使用者（zh-TW）

**這張票做什麼：** 舊服務已經停下、換模型做到一半時斷線，主機會自己退回原本的模型。

**做完之後：** 不需要重新連線，主機就會完成退回；如果新模型已通過全部檢查，就保留新模型。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.
