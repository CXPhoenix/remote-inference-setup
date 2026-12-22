---
id: T-0015
title: "Start and check, `restart` and the first `deploy`: Basalt"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0008, T-0013]
---

## Context

The same as T-0014 for Basalt.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

A first `deploy` and a `restart` of Basalt meet the same criteria. Settings are saved only after all four
checks have passed.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-01
- [ ] AC-14
- [ ] AC-19 (`restart` and first `deploy`)
- [ ] AC-20
- [ ] AC-21 (`restart` and first `deploy`)
- [ ] AC-23 (settings cannot be saved, first `deploy`)
- [ ] AC-30 (`restart` and first `deploy`)
- [ ] AC-41
- [ ] AC-59 (`restart`)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 1, 3, 18, 39, 40, 41, 42,
43, 44; section 2: 1, 6, 10, 11; section 3: 13; section 5: 6; section 7: 7.

### Settled in this ticket

These fill gaps of the spec.

- A Gateway that does not listen within 20 seconds of its start has failed.
- Shared behaviour uses the code T-0004, T-0005 and T-0007 put in common.
- The time that a health answer takes counts towards the load limit. The stand-in gains a state "still
  loading".
- If the health check of an installed Basalt asks for a key, `deploy` ends at once with that reason.
- After ending a process by force, `restart` and the first `deploy` wait until it is gone before they start
  another.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D4** The tests of a failing Gateway validation (AC-11, AC-59) may replace Caddy. All other tests keep
  the real one, except those the spec already lists.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 Basalt 的 `restart` 與首次 `deploy` 做到和 T-0014 一樣的事。

**做完之後：** Basalt 也要通過四項檢查才算成功；失敗時不留下半套部署。

**和 spec 不同、你已同意的地方：**

- 測試「Gateway 組態檔驗證失敗」時，可以用替身取代 Caddy。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last 3 items under "Settled in this ticket". No criterion and no dependency changed.
