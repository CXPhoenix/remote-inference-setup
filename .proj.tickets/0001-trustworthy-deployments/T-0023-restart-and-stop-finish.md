---
id: T-0023
title: "`restart` and `stop` finish without the connection, and every message is right"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0006, T-0014, T-0015]
---

## Context

After a lost connection the Operator has to know whether something changed and what to do.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

`restart` and `stop` continue to their normal end when the SSH session ends. After a lost connection or
Ctrl+C, each command says truthfully what is known and what to run next.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-24
- [ ] AC-25 (all but `prepare`)
- [ ] AC-60
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 5: 11, 12, 13, 14, 17.

## 給使用者（zh-TW）

**這張票做什麼：** `restart` 和 `stop` 執行到一半斷線時會繼續做完，而且每個指令的斷線說明都正確。

**做完之後：** 斷線後會說明結果未知並請你執行 `risu status`；只是查詢的指令會說明沒有做任何變更。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.
