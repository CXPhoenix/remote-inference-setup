---
id: T-0001
title: "Test base for all three Inference Engines"
epic: 0001-trustworthy-deployments
status: processing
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

### 2026-12-23 — test plan, proposed

Status: waiting for approval. No test has been written yet. An independent challenger reviewed a first
version; this one contains the corrections.

"Container" means one container per test, removed when the test ends.

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 1 | Project coverage command | Catches coverage that ignores `risu` child processes. Misses processes that are killed: they write no data. | A nested coverage run of existing CLI tests that need no container. Asserts that lines inside `cli.main` and `deploy.model_settings` ran; importing the modules is not enough | AC-54; matrix 10, row 4 | Works on Windows; the nested run writes nothing into the data of the outer run |
| 2 | Shipped package files | Catches a changed third-party script whose record was not updated. Misses whether the change is right. | Every third-party row of `SOURCES.md`: two hashes, the shipped one equals the shipped file. Replaces the present test, which reads only the first hash | AC-55; matrix 10, row 5 | Both third-party scripts must be in the record; hashes are taken over LF line endings |
| 3 | CLI, container | The main path through the installed `risu`: `deploy`, `status`, `key`, `stop`. Catches breaks between CLI, Transport, remote script, engine and Gateway. Misses what only a real engine does. | llama.cpp, vLLM and Basalt, one test each. Model from the hub stand-in, no `--revision`, no `--name` | AC-53 (first deploy and stop); matrix 10, row 3 | API model name `class-llm`; the engine reports a loaded model with the content of the newer revision; Gateway answers 401 without a key and with a wrong key, 200 with the key, 404 outside the API; API Key unchanged after each step; after `stop` neither port listens |
| 4 | CLI, container | Keeps from the present Basalt test what row 3 does not cover: `--model-path`, `--name`, `verify`, and `tunnel` from the Operator's computer | Basalt, one test, moved off `host_b` | none new (regression) | No key is read from the output of `deploy`, and no `status` wording is asserted: later tickets change both |
| 5 | Frozen v0.1.0 scripts over SSH, container | A healthy v0.1.0 Deployment exists as a starting point. Catches a fixture that silently uses current code. | llama.cpp, vLLM and Basalt, one test each, with the older revision named by commit | Ticket: v0.1.0 fixtures | Frozen are both scripts and the wrapper text that v0.1.0 sent, with recorded hashes; they are written to the paths v0.1.0 used; services run, the Gateway accepts the key, the loaded content is that of the older revision, the current `risu key` returns the same key |
| 6 | Remote script, action `limits` | The effective defaults are those of the spec. Misses whether they are obeyed; row 7 shows that. | Both deployment scripts print their limits, read by the code that uses them. The CLI does not offer the action. | AC-21, AC-30 and the reply check: default values only | Load 900 s (llama.cpp, vLLM), 1800 s (Basalt); reply 300 s; engine grace 45 s, 60 s (Basalt); Gateway grace 45 s |
| 7 | CLI, container whose SSH environment sets the limits | A shortened limit is obeyed: the command takes at least the shortened and far less than the default time, and the container shows that the step was reached (engine started; paused process had its stop signal pending or is gone). | Load, reply, Gateway grace and engine grace, for llama.cpp and Basalt | Ticket: limits are inputs | Gateway and engine grace have different values and are tested in separate `stop` runs; the load case has a container of its own and asserts nothing about what is left behind, which T-0014 and T-0015 define; an empty value means the default; another value that is not a positive whole number makes `deploy` stop before it starts a service, while `stop` uses the default |
| 8 | CLI, container | The same for the time a vLLM supervisor gives its child processes, which is separate code | vLLM, one test; the paused process is the supervisor's child | Ticket: grace periods are inputs | The value is fixed when the service starts, so it is set before `deploy` |
| 9 | CLI, container whose first process never collects ended processes | `stop` returns promptly there although the grace period is longer than before | Basalt, one test | none new (guards the new default) | The ended service counts as gone |

Inputs of the remote scripts: `RISU_LOAD_LIMIT_SECONDS`, `RISU_REPLY_LIMIT_SECONDS`,
`RISU_ENGINE_GRACE_SECONDS`, `RISU_GATEWAY_GRACE_SECONDS`, `RISU_VLLM_WORKER_GRACE_SECONDS`.

Test base, built inside the cycles above:

- The hub stand-in runs in the container and serves two commits of one small model per engine. Where `main`
  points is read from a file, so a later test can move it. SSH sessions reach the hub through `HF_ENDPOINT`
  in `/etc/environment`. pip and uv get their local package folder from `/etc/pip.conf` and
  `/etc/uv/uv.toml`. The shared image does not change.
- Caddy, uv and the Python packages are listed in one file with URL and SHA-256, downloaded once into the
  pytest cache folder and checked on every use. Deployment containers resolve no public names, so a missing
  entry fails instead of being downloaded.
- The engine stand-ins report path and API name of the loaded model as the pinned sources do: `/props`
  (llama.cpp b12864, Basalt v0.10.0) and `root` in `/v1/models` (vLLM 0.24.0).
- Two stand-in behaviours, because rows 7 and 8 need them here: never start to listen, and delay a chat
  reply that carries the valid key. Every other failure mode waits for its ticket.
- The `risu` helper runs the installed command without `uv run` in between, has a time limit, ends the whole
  process tree when it expires, and does not pass on an `HF_TOKEN` from the developer's environment.
- `host_a` and `host_b` stay for the existing tests, including the incomplete `llama-server` and the missing
  vLLM. Only the Basalt deployment leaves `host_b`.
- `tests/README.md` tells later tickets how to use the stand-ins, the container fixture, the v0.1.0 fixtures
  and the limits.

Known gaps:

- vLLM's supervisor gives its children 20 seconds, as in v0.1.0, which is less than the 45 seconds of AC-30.
  This ticket makes it an input and keeps the value; T-0008 delivers AC-30.
- Stand-ins are Python programs: they do not reproduce a real engine's process tree, and their executable is
  the Python interpreter.
- An engine that accepts connections but never answers while loading is left to T-0014 and T-0015.

Questions for the decision on this plan:

1. v0.1.0 has neither a Git tag nor a GitHub release. Proposed source of the frozen scripts: commit
   `6f55788`, the last one that changed `src/` and the present `origin/main`.
2. Basalt's grace periods are 20 seconds today. Proposed: set the defaults of the spec now (60 and 45), with
   row 9, instead of asserting other values here and changing them in T-0008.
3. The Basalt script ignores an archive of Caddy that is already present. Proposed: let it use one whose hash
   matches, as the other script does, so that the hash check stays under test without a download.
4. The two stand-in behaviours above, although the ticket's brief leaves failure modes to later tickets.
