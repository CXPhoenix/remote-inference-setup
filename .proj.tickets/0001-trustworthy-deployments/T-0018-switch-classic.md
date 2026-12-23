---
id: T-0018
title: "`switch`: llama.cpp and vLLM"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0016]
---

## Context

Changing the model is the riskiest thing an Operator does during a course.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

`switch` succeeds only when the new model has passed all four checks, also between llama.cpp and vLLM. What
can be checked is checked while the old service still runs. After a failure the earlier model comes back.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-07
- [ ] AC-08
- [ ] AC-09 (another name for the saved commit)
- [ ] AC-10
- [ ] AC-11
- [ ] AC-13 (`switch`)
- [ ] AC-15 (`switch`)
- [ ] AC-16 (`switch`)
- [ ] AC-17 (`switch`)
- [ ] AC-18 (`switch`)
- [ ] AC-19 (`switch`)
- [ ] AC-21 (`switch`)
- [ ] AC-23 (settings cannot be saved)
- [ ] AC-30 (`switch`)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 24, 25, 26, 27, 28, 29, 30,
31, 32, 33, 34, 35, 36, 37; section 2: 1, 6, 10; section 3: 11, 12, 15, 16, 21, 22, 23; section 4: 1, 2, 3,
4, 5, 6; section 5: 6; section 7: 7.

### Settled in this ticket

These fill gaps of the spec.

- Before a service is stopped, the executable that will be used is known to exist and to run.
- If it is missing, the message names `risu prepare` for that engine. The one `prepare` installed comes
  first, never the saved path on its own.
- After a failed `switch`, Gateway and Inference Engine use the same key, also when the key file was changed before
  it (see "Known gaps" of T-0002).

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D4** The tests of a failing Gateway validation (AC-11, AC-59) may replace Caddy. All other tests keep
  the real one, except those the spec already lists.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 llama.cpp 和 vLLM 換模型時，新模型通過檢查才算成功，失敗就退回舊模型。

**做完之後：** 下載和檢查都在舊服務還在執行時完成；換模型失敗，班級會用回原本的模型。

**和 spec 不同、你已同意的地方：**

- 測試「Gateway 組態檔驗證失敗」時，可以用替身取代 Caddy。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

### 2026-12-23 — additions after T-0002

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0002: the last
item under "Settled in this ticket". No criterion and no dependency changed.
