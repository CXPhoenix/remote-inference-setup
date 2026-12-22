---
id: T-0013
title: "`verify` and `status` tell the truth: Basalt"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: [T-0003, T-0012]
---

## Context

The same as T-0012 for Basalt, whose script makes its own checks.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

`verify` and `status` meet the same criteria for Basalt, with the same wording.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-34 (without *unfinished operation*)
- [ ] AC-35 (without *unfinished operation*)
- [ ] AC-36
- [ ] AC-37
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 50, 51, 52, 53, 56, 57, 58;
section 2: 4, 5, 7, 8, 9, 12, 13, 14, 15, 16; section 6: 7; section 7: 4; section 8: 8.

### Settled in this ticket

These fill gaps of the spec.

- The request fields that ask for no reasoning are listed per Inference Engine, or "none".
- At the Inference Engine's own port, 401 and 403 count as refusing a wrong key.
- If the Gateway gives no answer to a request without a key, the message adds that key checking could not be
  confirmed. The next command stays the one AC-35 gives.
- In `status`, an Inference Engine that answers with an error or cannot be read is "cannot determine".
- Every start of Basalt gets its own configuration file, which is never rewritten; the context is read from
  it.
- The place in the pinned Basalt sources that the stand-in's answers copy is recorded.
- The tests of T-0001 that recognise lines of `status` change together with its wording.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D2** On running services, a model-list request with the valid key that gets 502, 503 or 504 from the
  Gateway, or 503 from the Inference Engine's own port, while the engine's process listens, counts as no
  answer: `deploy` leaves the services running and says so. Requests without a key or with a wrong key, the
  path outside the API, the reply check, and every check while an operation starts services follow the spec.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 Basalt 的 `verify` 和 `status` 做到和 T-0012 一樣的事。

**做完之後：** 三種引擎的狀態說明用同一套文字；Basalt 也能說出實際載入的模型。

**和 spec 不同、你已同意的地方：**

- 服務執行中，帶正確 Key 查詢模型清單卻得到 502、503 或 504 時，算「忙碌」，`deploy` 不重新啟動服務。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

After this ticket, the master may propose a short check on a rented host that the real engines report their
loaded model as the stand-ins do. It needs the user's approval and gates nothing.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last item under "Settled in this ticket". No criterion and no dependency changed.
