---
id: T-0011
title: "Downloads continue, and revisions live side by side"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0009]
---

## Context

Models are large, and the file in use must not change under a running service.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

A partly downloaded model file is continued, and a complete one is not fetched again. Another revision of
the same file leaves the file in use unchanged on disk.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-12
- [ ] AC-28 (partly downloaded file present)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 27; section 3: 23; section
5: 9.

### Settled in this ticket

These fill gaps of the spec.

- Supplementary evidence, not a gate: one continuation against the real hub with a file large enough to be
  interrupted.
- The whole of AC-28 after a real disconnect belongs to T-0021, and after a killed installation to T-0025.
- The hub stand-in gains range requests and a slow download.
- For every Inference Engine a refused look-up or download ends with exit status 1; a file already on the Remote Host
  from another commit is not used instead.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D3** A download whose missing part does not fit on the disk is refused before it starts. If the hub
  gives no size, the download goes ahead.

## 給使用者（zh-TW）

**這張票做什麼：** 讓模型下載到一半可以接續，同一個檔案的新舊版本可以同時保留。

**做完之後：** 重跑時從中斷的地方繼續下載；下載新版本不會動到正在使用的檔案。

**和 spec 不同、你已同意的地方：**

- 磁碟放不下還沒下載的部分時，先拒絕，不開始下載。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges before the Basalt tickets T-0013, T-0015 and T-0017.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last item under "Settled in this ticket". No criterion and no dependency changed.

### 2026-12-23 — additions after T-0003

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0003: the last
item under "Settled in this ticket". No criterion and no dependency changed.
