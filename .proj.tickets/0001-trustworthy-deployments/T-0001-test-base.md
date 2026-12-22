---
id: T-0001
title: "Test base for all three Inference Engines"
epic: 0001-trustworthy-deployments
status: todo
blocked_by: []
---

## Context

Every later ticket needs the same starting point: the installed `risu` command, a real sshd container, and
stand-ins for the three Inference Engines and the model hub.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

The default test run drives a first `deploy`, `status`, `key` and `stop` through the CLI for llama.cpp, vLLM
and Basalt, each test in its own container. The hub stand-in serves two revisions of a small model. Coverage
counts Python code that runs in `risu` child processes.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-54
- [ ] AC-55
- [ ] AC-53 (first deploy and stop)

Matrix rows (counted from the top of each section, header excluded): section 10: 3, 4, 5.

### Settled in this ticket

These fill gaps of the spec.

- Fixtures create a healthy v0.1.0 Deployment of each Inference Engine from the frozen v0.1.0 scripts. Every
  later ticket uses them to show that such a Deployment keeps working.
- Caddy, uv and the Python packages the scripts install come from a local cache, so that a container per
  test does not download them again.
- Time limits and grace periods become inputs of the remote scripts; one test asserts the default values.
  The CLI does not expose them.
- Failure modes of the stand-ins arrive with the first ticket that needs them.
- The bundled-script record holds the hash as obtained and the hash as shipped, because later tickets change
  the scripts.

## 給使用者（zh-TW）

**這張票做什麼：** 建立後面所有 ticket 共用的測試環境：用替身代替三種推論引擎和模型下載站，但 SSH、Caddy 和 `risu` 指令都是真的。

**做完之後：** 跑一次測試，就能看到三種引擎都從首次部署做到停止；coverage 報告會計入 `risu` 子程序。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.
