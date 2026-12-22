---
id: T-0027
title: "Take over a v0.1.0 Deployment"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0018, T-0019]
---

## Context

Users of v0.1.0 should be able to upgrade without starting again.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

On a Remote Host with a healthy v0.1.0 Deployment, every v0.2.0 command works without a manual step and the
API Key is unchanged. A Deployment whose running model differs from its settings is reported and repaired by
`risu restart`.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-51
- [ ] AC-52
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 43; section 3: 25, 26;
section 10: 1, 2.

### Settled in this ticket

These fill gaps of the spec.

- The facts that a v0.1.0 record or process cannot give are listed per Inference Engine; every other fact is
  checked.
- The next operation that loads the model completes the record.
- A local model whose path looks like a downloaded one is tested.
- The v0.1.0 fixture gains a Deployment whose running model differs from its settings, for AC-52.
- Messages name `risu` commands, not the management script on the Remote Host.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D6** The management script that v0.1.0 left on the Remote Host is replaced by a notice that names the
  `risu` commands.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 v0.2.0 直接接手 v0.1.0 建立的部署。

**做完之後：** 升級後不必重新部署，Key 不變；設定和實際執行的模型不一致時會指出來，並可用 `risu restart` 修正。

**和 spec 不同、你已同意的地方：**

- v0.1.0 留在主機上的管理腳本，會換成請使用者改用 `risu` 指令的提示。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last 2 items under "Settled in this ticket". No criterion and no dependency changed.
