---
id: T-0002
title: "Only `risu key` shows an API Key"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0001]
---

## Context

The Operator decides when an API Key appears on screen, and text from a Remote Host must be harmless to the
terminal.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

No command other than `risu key` prints an API Key or the internal key. `deploy` and `switch` name `risu
key` when they finish. All remote text that RISU prints is free of control characters.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-42
- [ ] AC-43
- [ ] AC-50
- [ ] AC-45 (`risu key` with an unusable key file)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 60, 65, 66; section 8: 1;
section 9: 5, 6.

### Settled in this ticket

These fill gaps of the spec.

- `risu key` checks on the Operator's computer that the value has the form of a key before it prints it.
- This ticket owns the one definition of a usable key file; T-0020 replaces unusable ones.
- `restart` is covered like `deploy` and `switch`. Removing control characters leaves no visible rest of an
  escape sequence.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D5** Spaces, tabs and line ends before and after the key in the key file are ignored. The Gateway, the
  Inference Engine and `risu key` all use the trimmed value, and the file stays as it is. More than one line
  with content is unusable.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 API Key 只在執行 `risu key` 時出現，並清掉遠端文字中會影響終端機的控制字元。

**做完之後：** 投影螢幕時執行 `deploy`、`switch`、`restart` 都不會看到 Key；完成訊息會提醒用 `risu key` 取得。

**和 spec 不同、你已同意的地方：**

- Key 檔頭尾的空白和換行不算錯。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges first of T-0002, T-0003 and T-0004, which change the same scripts.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last item under "Settled in this ticket". No criterion and no dependency changed.
