---
id: T-0010
title: "`deploy` refuses different settings and prints the `switch` command"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0009]
---

## Context

The Operator should never replace a model by accident.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

`deploy` with settings that differ from the saved ones exits 1, changes nothing, lists each difference and
prints a `risu switch` command that is ready to paste. The API model name is kept unless a new one is given.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-01 (no model named)
- [ ] AC-02
- [ ] AC-06
- [ ] AC-09 (kept values and local rejection)
- [ ] AC-64 (the printed `risu switch` command)
- [ ] AC-67 (complete order)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 2, 10, 13, 15, 21; section
3: 3, 4, 6, 7, 8, 10, 14, 17, 18, 19, 20, 21, 24, 25; section 7: 5.

### Settled in this ticket

These fill gaps of the spec.

- Only options sent with the command count, never variables of the Remote Host's own environment.
- `switch` without a model is rejected locally, as in v0.1.0.
- `HF_ENDPOINT` and the inputs `RISU_*_SECONDS` are not options of a Deployment. The variables that are
  options are excluded by name; the rest of the environment stays.

## 給使用者（zh-TW）

**這張票做什麼：** 避免不小心換掉模型：設定不同時，`deploy` 拒絕並告訴你該用哪個 `switch` 指令。

**做完之後：** 會列出每一項差異，並印出可以直接貼上的指令；沒有指定名稱時，API 模型名稱保持不變。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges one after another with T-0011 and T-0012, which touch the same code.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last item under "Settled in this ticket". No criterion and no dependency changed.
