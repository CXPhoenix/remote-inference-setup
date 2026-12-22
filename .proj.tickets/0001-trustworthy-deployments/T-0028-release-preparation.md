---
id: T-0028
title: "Release preparation for v0.2.0"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0023, T-0026, T-0027]
---

## Context

The release has to say what changed, and the whole flow has to be shown in one place.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

For each Inference Engine one test walks through first deploy, same deploy again, deploy after an
interruption, successful switch, failed switch with return, restart and stop, and asserts after each step
that the API Key is unchanged. README, messages and release note describe v0.2.0.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-44
- [ ] AC-53
- [ ] AC-57 (all but the tag)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 8: 2; section 10: 3, 7.

### Settled in this ticket

These fill gaps of the spec.

- AC-56 on a rented host and the tag follow after this ticket, at the epic close-out. They are not part of
  it.

## 給使用者（zh-TW）

**這張票做什麼：** 發行 v0.2.0 前的最後準備：完整流程測試、README 和 release note。

**做完之後：** 三種引擎都從頭到尾測過一遍，每一步 Key 都不變；文件說明升級方式和行為改變。實機測試和 tag 在這張之後進行。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.
