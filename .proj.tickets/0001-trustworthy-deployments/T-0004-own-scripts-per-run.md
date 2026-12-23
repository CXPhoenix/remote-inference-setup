---
id: T-0004
title: "Each command runs its own scripts"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0001]
---

## Context

Two commands can overlap, also from different RISU versions, and each must run exactly the scripts of its
own version.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

Commands that overlap in time never run each other's incomplete or replaced scripts. `stop` and `status`
also work when the disk of the Remote Host is full.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-65
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 6: 4.

### Settled in this ticket

These fill gaps of the spec.

- Decides where code shared by both engine families lives, in which language, and how it ships with the
  package. Later tickets build on it, so the plan states it for the user's approval.
- `stop` and `status` need no free disk space.
- Scripts of finished runs do not pile up on the Remote Host.
- Tests run `status` and `stop` of both deployment scripts with a full `/tmp` and with a full `/workspace`,
  also on Bash 5.0 (Ubuntu 20.04).
- The file that holds the time limits is one of the script files of a run; `stop` and `status` do not have
  to write it.
- Whatever replaces the upload, the two Hugging Face token variables of the Remote Host leave the environment before
  any other command runs, and only a model download gets one back (T-0003).

## 給使用者（zh-TW）

**這張票做什麼：** 讓每次執行都使用自己版本的腳本，不會和同時執行的另一個指令互相蓋掉。

**做完之後：** 兩個指令同時執行時各用各的腳本；遠端磁碟滿了，`stop` 和 `status` 仍然可用。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges after T-0002 and T-0003.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last 2 items under "Settled in this ticket". No criterion and no dependency changed.

### 2026-12-23 — additions after T-0003

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0003: the last
item under "Settled in this ticket". No criterion and no dependency changed.
