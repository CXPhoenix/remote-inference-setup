---
id: T-0003
title: "Keys and the Hugging Face token reach only their recipients"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0001]
---

## Context

A Hugging Face token serves one download, and keys belong in no process's arguments.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

No process on the Remote Host has an API Key or the internal key in its arguments. `HF_TOKEN` exists only in
the download step and the RISU processes that hand it over. RISU's loopback requests ignore proxy settings.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-46
- [ ] AC-48
- [ ] AC-49
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 8: 9, 11; section 9: 1, 2, 3,
4.

### Settled in this ticket

These fill gaps of the spec.

- Looking up which commit a revision points to is part of the download step.
- Files that hold a key are readable by root only.
- Tests inspect every process during installation steps as well as during requests and downloads.

## 給使用者（zh-TW）

**這張票做什麼：** 確保 API Key 不出現在程序參數中，Hugging Face token 只交給下載模型的步驟。

**做完之後：** 三種引擎部署期間和執行期間，都查不到不該有 Key 或 token 的程序。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges after T-0002 and before T-0004.
