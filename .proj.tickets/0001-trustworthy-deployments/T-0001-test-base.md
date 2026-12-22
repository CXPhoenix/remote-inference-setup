---
id: T-0001
title: "Test base for all three Inference Engines"
epic: 0001-trustworthy-deployments
status: review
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

### 2026-12-23 — test plan, approved

Decided by the master under the user's advance acceptance of 2026-12-22: the plan is approved on condition of
the corrections named after "Known gaps", which this version contains; the four proposals below are accepted.
The user has not reviewed the plan personally and can reverse it.

"Container" means one container per test, removed when the test ends.

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 1 | Project coverage command | Catches coverage that ignores `risu` child processes. Misses processes that are killed: they write no data. | A nested coverage run of existing CLI tests that need no container. Asserts that lines inside `cli.main` and `deploy.model_settings` ran; importing the modules is not enough | AC-54; matrix 10, row 4 | Works on Windows; the nested run writes nothing into the data of the outer run |
| 2 | Shipped package files | Catches a changed third-party script whose record was not updated. Misses whether the change is right. | Every third-party row of `SOURCES.md`: two hashes, the shipped one equals the shipped file. Replaces the present test, which reads only the first hash | AC-55; matrix 10, row 5 | Both third-party scripts must be in the record; the hashes as obtained are also fixed in the test, so that changing both columns together fails; hashes are taken over LF line endings |
| 3 | CLI, container | The main path through the installed `risu`: `deploy`, `status`, `key`, `stop`. Catches breaks between CLI, Transport, remote script, engine and Gateway. Misses what only a real engine does. | llama.cpp, vLLM and Basalt, one test each. Model from the hub stand-in, no `--revision`, no `--name` | AC-53 (first deploy and stop); matrix 10, row 3 | All four commands exit 0; `status` names the engine and shows it running, without fixing the full wording; API model name `class-llm`; the engine reports a loaded model with the content of the newer revision; Gateway answers 401 without a key and with a wrong key, 200 with the key, 404 outside the API; the value of the first `risu key` is the baseline and is compared after every later step, also after `stop`; after `stop` neither port listens |
| 4 | CLI, container | Keeps from the present Basalt test what row 3 does not cover: `--model-path`, `--name`, `verify`, and `tunnel` from the Operator's computer | Basalt, one test, moved off `host_b` | none new (regression) | No key is read from the output of `deploy`, and no `status` wording is asserted: later tickets change both |
| 5 | Frozen v0.1.0 scripts over SSH, container | A healthy v0.1.0 Deployment exists as a starting point. Catches a fixture that silently uses current code. | llama.cpp, vLLM and Basalt, one test each. By default no revision was given: `main` points to the older revision during the deployment and is moved to the newer one afterwards. Settings are parameters of the fixture | Ticket: v0.1.0 fixtures | Frozen are both scripts and the wrapper text that v0.1.0 sent, with recorded hashes; they are written to the paths v0.1.0 used, by code that does not import `risu`; services run, the Gateway accepts the key, the loaded content is that of the older revision, the current `risu key` returns the same key |
| 6 | Remote script, action `limits` | The effective defaults are those of the spec, and unusable values fall back to them. Misses whether limits are obeyed; rows 7 and 8 show that. | Both deployment scripts print their limits, read by the code that uses them. The action only reads and leaves no file. The CLI does not offer it. | AC-21, AC-30 and the reply check: default values only | Load 900 s (llama.cpp, vLLM), 1800 s (Basalt); reply 300 s; engine grace 45 s, 60 s (Basalt); Gateway grace 45 s; time a vLLM supervisor gives its children 20 s, which T-0008 will change. Empty, `0`, negative, `08`, text: the default |
| 7 | CLI, container whose SSH environment sets the limits | A shortened limit is obeyed. Time is measured from the moment the container shows that the step was entered (engine started; stop signal pending at the paused process; stand-in received a chat request with the valid key) and must lie within a stated tolerance of the shortened value. The seam is the CLI on purpose, although the CLI does not offer the limits: it is the way later tickets shorten them. | Load, reply, Gateway grace and engine grace, for llama.cpp and Basalt | Ticket: limits are inputs | Gateway and engine grace have different values and are tested in separate `stop` runs; the load case has a container of its own and asserts nothing about what is left behind, which T-0014 and T-0015 define |
| 8 | CLI, container | The same for the time a vLLM supervisor gives its child processes, which is separate code | vLLM, one test; the paused process is the supervisor's child | Ticket: grace periods are inputs | The value is fixed when the service starts, so it is set before `deploy`; the grace period of the parent is longer than the value under test |
| 9 | CLI, container whose first process never collects ended processes | `stop` returns promptly there although the grace period is longer than before | Basalt, one test | none new (guards the new default) | The ended service counts as gone |
| 10 | CLI, container with a damaged Caddy archive in the place of the cached one | A damaged archive is not installed. | Basalt, one test | none new (guards question 3) | `deploy` exits 1 and no Gateway executable is installed; public names do not resolve, so nothing replaces the archive |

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
- Two stand-in behaviours, because row 7 needs them here (row 8 needs none): never start to listen, and delay a chat
  reply that carries the valid key. Every other failure mode waits for its ticket.
- The `risu` helper runs the installed command without `uv run` in between, has a time limit, ends the whole
  process tree when it expires, and does not pass on an `HF_TOKEN` from the developer's environment,
  though a test can give one. It can also start the command, watch it and interrupt it.
- `host_a` and `host_b` stay for the existing tests, including the incomplete `llama-server` and the missing
  vLLM. The Basalt deployment, and the two failing deployments that leave files behind, get containers of
  their own.
- `tests/README.md` tells later tickets how to use the stand-ins, the container fixture, the v0.1.0 fixtures
  and the limits. The container fixture accepts further `docker run` options.
- v0.1.0 Basalt looks only for a Caddy executable, so its fixture unpacks the checked archive to that place. uv
  is in `/usr/local/bin` of every deployment container, where all scripts find it.
- Limits and `HF_ENDPOINT` are not options of a Deployment: they are not compared, saved or shown in a printed
  command.

Known gaps:

- vLLM's supervisor gives its children 20 seconds, as in v0.1.0, which is less than the 45 seconds of AC-30.
  This ticket makes it an input and keeps the value; T-0008 delivers AC-30.
- Stand-ins are Python programs: they do not reproduce a real engine's process tree, and their executable is
  a copy of the Python interpreter under the name of the engine.
- An engine that accepts connections but never answers while loading is left to T-0014 and T-0015.

Corrections required for the approval: rows 2, 3, 5, 6, 7, 8 and 10, the boundary of limits and `HF_ENDPOINT`,
and separate containers for the two failing deployments. No parallel test runner is added now; if the full run
takes more than five minutes, a proposal with figures goes to the master.

Proposals, all accepted:

1. v0.1.0 has neither a Git tag nor a GitHub release. Proposed source of the frozen scripts: commit
   `6f55788032aec1a5b47bce82576f826f54ede6a0`, the last one that changed `src/` and the present `origin/main`.
2. Basalt's grace periods are 20 seconds today. Proposed: set the defaults of the spec now (60 and 45), with
   row 9, instead of asserting other values here and changing them in T-0008.
3. The Basalt script ignores an archive of Caddy that is already present. Proposed: let it use one whose hash
   matches, as the other script does, so that the hash check stays under test without a download.
4. The two stand-in behaviours above, because this is the first ticket that needs them.

### 2026-12-23 — implementation done, coverage report

Command: `uv run pytest --cov=risu --cov-report=term-missing`, run one test after the other on the working tree
that the commit before this entry records. Exit status 0, `68 passed in 329.86s (0:05:29)`.

```text
Name                    Stmts   Miss  Cover   Missing
src\risu\__init__.py        0      0   100%
src\risu\cli.py           162     20    88%   49-50, 160, 175, 210, 224-229, 278, 284, 290, 296, 303-306, 311
src\risu\deploy.py         83     20    76%   41, 69, 71, 77, 84, 91, 93, 98, 100, 102, 127, 152, 178-190
src\risu\preflight.py      38      1    97%   80
src\risu\transport.py      82      4    95%   113, 155-156, 178
TOTAL                     365     45    88%
```

Before this ticket the same command showed `cli.py` and `deploy.py` at 0%.

| Seam | Tests | Measured coverage | Acceptance criterion | Uncovered, and why |
|---|---|---|---|---|
| Project coverage command (row 1) | `test_coverage.py` | `cli.py` 88%, `deploy.py` 76% | AC-54 | Killed processes write no data |
| Shipped package files (row 2) | `test_cli.py`, third-party record | no number: not Python | AC-55 | Whether a change to a script is right |
| CLI, first deployment to stop (row 3) | `test_deployment.py`, 3 engines | `cli.py`, `deploy.py`, `transport.py` as above | AC-53 (first deploy and stop) | Behaviour of real engines (AC-56) |
| CLI, local model, `verify`, `tunnel`, damaged archive, uncollected processes (rows 4, 9, 10) | `test_basalt.py` | as above | none new | The download of Caddy itself; private glibc and cuBLAS paths, out of scope in the spec |
| Frozen v0.1.0 scripts (row 5) | `test_v010.py`, 3 engines | no number: Bash and its Python | v0.1.0 fixtures | `HF_REVISION` and `HF_TOKEN` as settings of the fixture were not run |
| Remote script, `limits` (row 6) | `test_limits.py`, both scripts | no number: remote scripts have none | AC-21, AC-30, reply check: default values only | Whether the full default times are obeyed; only shortened ones are |
| CLI with shortened limits (rows 7, 8) | `test_shortened_limits.py` | as above | limits are inputs | Load limit of vLLM (same code as llama.cpp); the two limits of the streaming request in `verify`, checked once by hand; an engine that accepts connections but never answers (T-0014, T-0015) |

Python lines not covered: `prepare` (`cli.py` 224-229, `deploy.py` 178-190) belongs to T-0006; the others are
error messages and rejections that no part of this ticket changes.

Differences from the approved plan:

- Basalt measures its limits with the time since boot instead of counting rounds.
- The v0.1.0 fixture repeats a first deployment that did not succeed.
- The shortest time from the start of Basalt to its first check is now one second instead of none.
