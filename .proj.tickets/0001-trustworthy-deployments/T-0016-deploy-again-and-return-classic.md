---
id: T-0016
title: "`deploy` again, and the earlier model comes back after a failure: llama.cpp and vLLM"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0010, T-0014]
---

## Context

Rerunning must always be safe. A `deploy` that restarts services must also be able to return.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

`deploy` with equal settings leaves a healthy or merely busy service alone. When it has to restart one, it
says why. If that fails, the earlier model comes back, or everything is stopped and both errors are shown.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-03
- [ ] AC-04
- [ ] AC-05
- [ ] AC-13
- [ ] AC-15
- [ ] AC-16
- [ ] AC-17
- [ ] AC-18
- [ ] AC-19 (`deploy` again and return)
- [ ] AC-21 (`deploy` again and return)
- [ ] AC-23 (settings cannot be saved)
- [ ] AC-30 (`deploy` again and return)
- [ ] AC-59 (`deploy`)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 4, 5, 6, 7, 8, 9, 11, 12,
14, 16, 17, 19, 20; section 2: 4, 5, 6, 7, 8, 9, 12, 13, 14, 15, 16; section 3: 1, 2, 5, 9; section 4: 1, 2,
3, 4, 5, 6; section 5: 6; section 7: 7.

### Settled in this ticket

These fill gaps of the spec.

- The return is shown here with `deploy`; T-0018 uses it for `switch`.
- Returning works from the saved settings and needs nothing from the SSH session.
- After the return, Gateway and Inference Engine use the same key, also when the key file was changed before the
  failed operation.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D2** On running services, a model-list request with the valid key that gets 502, 503 or 504 from the
  Gateway, or 503 from the Inference Engine's own port, while the engine's process listens, counts as no
  answer: `deploy` leaves the services running and says so. Requests without a key or with a wrong key, the
  path outside the API, the reply check, and every check while an operation starts services follow the spec.
- **D4** The tests of a failing Gateway validation (AC-11, AC-59) may replace Caddy. All other tests keep
  the real one, except those the spec already lists.

## 給使用者（zh-TW）

**這張票做什麼：** 讓重跑 `deploy` 不干擾正常的服務，並讓失敗時能退回原本的模型（llama.cpp、vLLM）。

**做完之後：** 服務正常時重跑，程序完全不動；需要重新啟動卻失敗時，會退回原本的模型，或清楚說明兩個錯誤。

**和 spec 不同、你已同意的地方：**

- 服務執行中，帶正確 Key 查詢模型清單卻得到 502、503 或 504 時，算「忙碌」，`deploy` 不重新啟動服務。
- 測試「Gateway 組態檔驗證失敗」時，可以用替身取代 Caddy。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

### 2026-12-23 — additions after T-0002

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0002: the last
item under "Settled in this ticket". No criterion and no dependency changed.
