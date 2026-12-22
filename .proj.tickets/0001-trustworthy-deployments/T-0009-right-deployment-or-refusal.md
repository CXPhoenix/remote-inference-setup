---
id: T-0009
title: "The right Deployment, or a clear refusal"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0007]
---

## Context

A Remote Host can have settings of both engine families, or settings that cannot be read.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

Commands without `--engine` act on the family that has a state, or ask for `--engine`. Without a Deployment,
with unreadable settings, or with services of the other family running, they refuse with one clear message
and change nothing.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-40
- [ ] AC-58 (`switch`, `restart`, `verify`)
- [ ] AC-62
- [ ] AC-64 (the printed `risu stop` command)
- [ ] AC-67 (the first six refusals)
- [ ] AC-68
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 22, 23, 38, 55, 63, 64;
section 3: 19; section 7: 9, 10, 11, 12.

### Settled in this ticket

These fill gaps of the spec.

- Saved settings gain the model source, requested revision, commit, size and modification time, and tell
  whether model and executable are intact. T-0010 and T-0012 make this visible.
- For a v0.1.0 Basalt record, repository and file are derived from the saved path. A path that does not have
  that form is a local model.
- The message of AC-68 says that the later first `deploy` stops a running service.

## 給使用者（zh-TW）

**這張票做什麼：** 讓指令找對要操作的 Deployment；找不到、讀不到或有另一種引擎在執行時，清楚拒絕。

**做完之後：** 兩種引擎都有設定時會請你加上 `--engine`；設定檔壞掉時會指出是哪個檔案，不會亂改。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.
