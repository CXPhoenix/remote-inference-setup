---
id: T-0001
title: "Test base for all three Inference Engines"
epic: 0001-trustworthy-deployments
status: done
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

- [x] AC-54
- [x] AC-55
- [x] AC-53 (first deploy and stop)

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
| 10 | CLI, container with a damaged Caddy archive in the place of the cached one | A damaged archive is not installed. | Basalt, one test | none new (guards proposal 3) | `deploy` exits 1 and no Gateway executable is installed; public names do not resolve, so nothing replaces the archive |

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

### 2026-12-23 — implementation done

Coverage run on the first complete version (product and tests of commit d135e3d): exit status 0, 68 passed in
5 min 29 s. The coverage report below replaces the first one, which described untested options as error messages.

Differences from the approved plan, accepted by the master under the user's advance acceptance of 2026-12-22:

- Basalt counts its limits in rounds of a fixed length. While loading it waits one second before the first check
  and then checks every second; before, it checked every five seconds. The time of a health answer that takes
  less than its limit of five seconds is not counted.
- For llama.cpp and vLLM the engine's grace period is 45 seconds or the input. It no longer grows with
  `SHUTDOWN_GRACE_SECONDS`, which the CLI does not set; the Gateway's still does.
- The v0.1.0 fixture repeats a deployment that did not succeed, once, and reports that as a warning. No test of
  the current scripts repeats anything.
- Caddy is fetched like the other archives: HTTPS only, no curl configuration file, no progress bar.
- A cached archive with a wrong hash is replaced only by a complete download with the right one.

### 2026-12-23 — pytest-xdist

Decided by the master under the user's advance acceptance of 2026-12-22: `pytest-xdist` joins the development
dependencies, because the full run takes more than five minutes. It is not in the released package and not in
the default options; at most `-n 4`; the final gate stays sequential. Several workers may build the shared image
and fill an empty download cache at the same time; both were tried.

### 2026-12-23 — review and security review

Reviewed: `e0a6bc9..8b0d692`, by independent reviewers for standards, requirements and security, and one more
for false positives. No high-severity finding, no confirmed vulnerability. Security report:
[security-T-0001.md](../../.proj.specs/0001-trustworthy-deployments/review/security-T-0001.md).

Decided by the master under the user's advance acceptance of 2026-12-22. The ids are those of the reviewers'
reports, which are not committed; the text of each row stands on its own.

| Finding | Decision |
|---|---|
| Basalt's `stop` and restart must wait until the process has really ended (S-01, N1, N2, N6) | Fixed for the grace period: a process is identified by id and start time, and has ended when it is gone, or is a zombie with no other thread. New plan row 11. See the second review below for its limits |
| The test of a damaged archive could pass without reaching the hash check (S-02, A5) | Fixed |
| The reply-limit test allowed more time than an unrelated default (S-03) | Fixed |
| Coverage report wrong about untested options (A1); incomplete lists (A6, A10, A11, S-05, S-06, S-07, A21, A22) | Corrected in this file |
| Reply limit of the streaming request had no test | Test added for the time until the answer starts; the total time of an answer that has started stays uncovered |
| The health request while Basalt loads needs no key | It sends none; the source of Basalt v0.10.0 is named in the stand-in |
| Narrow time window, early check of Caddy, `PYTHONSAFEPATH`, folder modes, warning on repeat, missing assertions, unlisted scripts, message for a wrong hash, forwarding, key on stdin, `..` in the hub, names and duplicates (S-04, S-08, S-09, S-11 to S-13, S-15, N3, N5, N8, N9, N12, N13, A19, A24, B2, B3, B6, B7) | Fixed |
| Wording (A3, A4, A7 to A9, A12 to A16, A18, A20, A23, S-10) | Corrected |
| Approval by the master instead of the user (A2) | Unchanged: rests on the user's advance acceptance, recorded here |
| References to later tickets (A17); a test asserts that a process is a zombie (A25) | Unchanged: no instructions in them; the assertion proves the precondition |
| Shared constants and fixtures (B1, B5); parameters without a user yet (B4) | Unchanged: tidying waits for a second user; the parameters are part of the plan |
| Key needed for `/v1/models` in the llama.cpp stand-in (S-14); package names (N13) | Checked against the pinned sources: correct |
| Cached archive, upper bound of the limits, inherited environment, programs found by name (N4, N7, N10, N11) | Not defects |

Added plan row, approved with these decisions:

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 11 | CLI, container; the stand-in's main thread ends on the stop signal while another thread listens for four more seconds | `stop` returns only when the engine has really ended | Basalt, one test | none new (guards the first finding) | The port is closed when `stop` returns, and that is at least four seconds after the stand-in began to end |

### 2026-12-23 — second review

Reviewed: `8b0d692..9175acb`, by two new independent reviewers; one tried to refute the stop flow of Basalt. No
confirmed vulnerability. Decided by the master under the user's advance acceptance of 2026-12-22:

| Finding | Decision |
|---|---|
| A state that cannot be read counted as "ended" (F1) | Fixed. It is an error in `stop`, `status`, `verify` and the start of services: exit status not 0, the record stays, the message says that the service may still run. Reading needs no temporary file |
| Waiting depended on a clock (F4, F5) | Fixed by counting rounds; no clock is read |
| Same process confirmed again before a signal; a newer record is kept (F6) | Fixed |
| Which process a record belongs to (F2) | Deciding that is T-0007's task |
| Child processes, and checks after ending by force (F3) | Left to T-0008 and T-0015 |
| Statements wider than what is guaranteed (SPEC-1, SPEC-2, F7, F8, STD-1, SPEC-9) | Corrected in this file and in the security report |
| Test of row 11, time windows, `PYTHONSAFEPATH`, download cache, stand-in paths, texts (SPEC-3, SPEC-5 to SPEC-8, STD-3 to STD-5, F9) | Fixed |
| When the security report is committed (STD-2) | With the fixes on this branch; the branch is not pushed alone |

One-off checks of the stop flow, all on the functions of `deploy_basalt.sh`:

| Check | Image | Result |
|---|---|---|
| Full `/tmp` | `ubuntu:20.04`, digest `sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214`, Bash 5.0.17 | process ended, record removed |
| Full `/tmp` | `risu-test-sshd`, Bash 5.2.21 | process ended, record removed |
| `/proc/uptime` that never advances | `risu-test-sshd` with `--privileged` | process that ignores the stop signal ended by force after its grace period of 2 s, record removed |
| State that cannot be read | `ubuntu:18.04` (Bash 4.4.20), `ubuntu:20.04`, `risu-test-sshd`, each with `--privileged` | exit status 1, message, process alive, record kept, no signal |

Command form, `<scripts>` being the folder with the check scripts, which the master holds for T-0004 and T-0008:

```bash
docker run --rm --tmpfs /tmp:size=64k -v "<repo>/src/risu/remote:/r:ro" -v "<scripts>:/x:ro" ubuntu:20.04 bash /x/stop-check.sh fulltmp
```

### 2026-12-23 — third review and end-to-end check

Reviewed: `9175acb..8631bf1`, only the stop flow of Basalt and its tests, by one new independent reviewer. No
finding above low severity in the code. Decided by the master under the user's advance acceptance of 2026-12-22:

| Finding | Decision |
|---|---|
| A state that opens but fails while being read (F1) | Fixed: also an error. Checked on Bash 4.4, 5.0 and 5.2 |
| The health request read a curl configuration file, which could shorten the load limit (F3) | Fixed for the health request |
| One line of the checks above claimed more than its result showed (F2) | Corrected |
| Upper limit in row 11, reason of a failed load, a comment, a check without effect (F4 to F7) | Fixed |
| Reading may block while the kernel holds the process (F8) | Recorded only; no case is known |
| Bash 4.4 with an empty file (F9) | Tried: no defect |
| No further review round | The changes are small; the parent checks them and repeats the one-off checks |

End-to-end, on commit 8631bf1, surface: the installed `risu.exe` on Windows against local sshd containers with
stand-in engines. For llama.cpp, vLLM and Basalt: `preflight`, `deploy` from the hub, `status`, `key`, `verify`,
`stop`, `restart`, `verify`, `stop`. Every command ended with exit status 0, except `preflight` for llama.cpp,
because the stand-in did not answer `--version`; it does now, and the test of row 3 starts with `preflight`. The
Gateway answered 401 without a key, 401 with a wrong key, 200 with the key and 404 outside the API. The API Key
never changed. `status`, `key` and `stop` also worked on the v0.1.0 fixture of each engine. Not covered: real
engines and GPUs, a real console, `switch`, `prepare`.

### 2026-12-23 — coverage report

The numbers below are those of the final gate on `303e75014c1495b8243138625366327bf55d5b71` (last entry); the
gates on `29b434e` and `a7d58dc` gave the same table. Earlier runs of the full suite with `-n 4`, all passed:
130.71s (empty download cache), 110.04s, 124.73s; 114.66s, 115.84s, 118.80s; 118.94s with 72 tests; 127.65s,
126.36s, 125.60s and 129.30s with 73 tests.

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
| CLI, `preflight`, first deployment to stop (row 3) | `test_deployment.py`, 3 engines | as above | AC-53 (first deploy and stop) | Behaviour of real engines (AC-56) |
| CLI, Basalt: local model, `verify`, `tunnel`, damaged archive, uncollected and slowly ending processes, unusable process records (rows 4, 9, 10, 11, 12) | `test_basalt.py` | as above | none new | The download of Caddy itself; private glibc and cuBLAS paths (out of scope in the spec); a `stop` while a `restart` replaces the process (T-0024); deciding which process a record belongs to (T-0007); what follows ending by force (T-0008, T-0015); a state that cannot be read, checked once by hand because it needs a privileged container |
| Frozen v0.1.0 scripts (row 5) | `test_v010.py`, 3 engines | no number: Bash and its Python | v0.1.0 fixtures | The `settings` of the fixture have no test yet; a local model, name and context were tried once by hand, `HF_REVISION` and `HF_TOKEN` were not |
| Remote script, `limits` (row 6) | `test_limits.py`, both scripts | no number | AC-21, AC-30, reply check: default values only | Whether the full default times are obeyed; only shortened ones are |
| CLI with shortened limits (rows 7, 8) | `test_shortened_limits.py` | as above | limits are inputs | Load limit of vLLM: same function as llama.cpp, a further container would repeat it; an engine that accepts connections but never answers (T-0014, T-0015); the total time of a streaming answer that has started: checked once by hand, a test needs one more stand-in behaviour |

Python lines not covered:

- Options without a test in this ticket: `--revision` (`deploy.py` 91), `HF_TOKEN` (93), `--name` alone (98),
  `--context` (100), `--parallel` (102), `key --engine` (152). They belong to the tickets on the token (T-0003),
  on different settings (T-0010) and on commands that need `--engine` (T-0009).
- `prepare` (`cli.py` 224-229, `deploy.py` 178-190): T-0006.
- `cli.py` 160 and 210 (a script that asks on a terminal), 311 (module started directly); the remaining lines are
  rejections and error messages that this ticket does not change.

### 2026-12-23 — final gate

Released by the master for `29b434ecdef637c78ca2fe4db2d0f706c68016aa`; the tree was clean and contained `main` at
`e0a6bc9d44edc44741f765470eb1233df91a6ccd`. Run once, one test after the other:

```bash
uv run pytest --cov=risu --cov-report=term-missing
```

Exit status 0. Output, complete except that `<repo>` replaces the local path:

```text
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
rootdir: <repo>
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, xdist-3.9.0
collected 72 items

tests\test_basalt.py ....                                                [  5%]
tests\test_cli.py ...............                                        [ 26%]
tests\test_core.py ..                                                    [ 29%]
tests\test_coverage.py .                                                 [ 30%]
tests\test_deployment.py ...                                             [ 34%]
tests\test_limits.py ...................                                 [ 61%]
tests\test_parse.py .........                                            [ 73%]
tests\test_remote_script.py ...                                          [ 77%]
tests\test_shortened_limits.py .....                                     [ 84%]
tests\test_transport.py .......                                          [ 94%]
tests\test_v010.py ....                                                  [100%]

=============================== tests coverage ================================
______________ coverage: platform win32, python 3.14.11-final-0 _______________

Name                    Stmts   Miss  Cover   Missing
-----------------------------------------------------
src\risu\__init__.py        0      0   100%
src\risu\cli.py           162     20    88%   49-50, 160, 175, 210, 224-229, 278, 284, 290, 296, 303-306, 311
src\risu\deploy.py         83     20    76%   41, 69, 71, 77, 84, 91, 93, 98, 100, 102, 127, 152, 178-190
src\risu\preflight.py      38      1    97%   80
src\risu\transport.py      82      4    95%   113, 155-156, 178
-----------------------------------------------------
TOTAL                     365     45    88%
======================= 72 passed in 367.89s (0:06:07) ========================
```

HEAD and tree were unchanged afterwards and no test container was left. The coverage report above holds these
numbers. Only this ticket file changes after the gated commit.

READY TO MERGE at 29b434ecdef637c78ca2fe4db2d0f706c68016aa

### 2026-12-23 — merge committee

NOT READY: the line above is void. Before the merge three models reviewed the whole branch at `29b434e`; each voted
"agree after changes". The result of the gate on that commit stays recorded. Decided by the master under the
user's advance acceptance of 2026-12-22:

| Finding | Decision |
|---|---|
| Basalt's record of a process | Fixed: only a single line with a positive whole number is a record; anything else counts as no record, and no process is signalled |
| llama.cpp and vLLM script: definition of the limits | Fixed: needs no temporary file, and an error in it is not hidden |
| Tests of the grace periods | Fixed: the observer is ready before `stop` starts; the test of Basalt's engine proves the forced end |
| Test of `status` in the main path | Fixed: it recognises an explicit state |
| Wording about T-0007 | Corrected above |
| Load limit when health answers slowly | Left to T-0014 and T-0015 |
| Review of these changes | The committee looks at the new commit again; no further round of stages 6 and 7 |

Added plan row, approved with these decisions:

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 12 | CLI, container; the record of the engine's process is replaced | An unusable record counts as no record, and the process it happens to name is left alone | Basalt, one test | none new (guards the first finding) | Two lines, `0`, an empty file, a number followed by a NUL byte and text, a FIFO: `status` and `stop` exit 0, `status` shows the engine stopped, the record is gone, the other process gets no signal |

One-off checks, repeated on the committed version: those of the second review, a state that fails while being read,
and these two:

| Check | Image | Result |
|---|---|---|
| Unusable records: two lines, `0`, a leading zero, text, empty, a number followed by a NUL byte and text, a FIFO | `ubuntu:18.04`, `ubuntu:20.04`, `risu-test-sshd` | exit status 0, record removed, no signal; a valid record without a final newline is used |
| llama.cpp and vLLM script with a full `/tmp`: `limits`, `status`, `stop` | `python:3.9-slim-buster`, digest `sha256:320a7a4250aba4249f458872adecf92eea88dc6abd2d76dc5c0f01cac9b53990`, Bash 5.0.3 | exit status 0 for all three |

### 2026-12-23 — gate on a7d58dc, not the final one

Released by the master for `a7d58dc143aefe28c91e5aea1e3cb8528d71fa9d`; clean tree that contained `main` at
`e0a6bc9d44edc44741f765470eb1233df91a6ccd`. `uv run pytest --cov=risu --cov-report=term-missing`, run once, one test
after the other: exit status 0. Output, complete except that `<repo>` replaces the local path:

```text
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
rootdir: <repo>
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, xdist-3.9.0
collected 73 items

tests\test_basalt.py .....                                               [  6%]
tests\test_cli.py ...............                                        [ 27%]
tests\test_core.py ..                                                    [ 30%]
tests\test_coverage.py .                                                 [ 31%]
tests\test_deployment.py ...                                             [ 35%]
tests\test_limits.py ...................                                 [ 61%]
tests\test_parse.py .........                                            [ 73%]
tests\test_remote_script.py ...                                          [ 78%]
tests\test_shortened_limits.py .....                                     [ 84%]
tests\test_transport.py .......                                          [ 94%]
tests\test_v010.py ....                                                  [100%]

=============================== tests coverage ================================
______________ coverage: platform win32, python 3.14.11-final-0 _______________

Name                    Stmts   Miss  Cover   Missing
-----------------------------------------------------
src\risu\__init__.py        0      0   100%
src\risu\cli.py           162     20    88%   49-50, 160, 175, 210, 224-229, 278, 284, 290, 296, 303-306, 311
src\risu\deploy.py         83     20    76%   41, 69, 71, 77, 84, 91, 93, 98, 100, 102, 127, 152, 178-190
src\risu\preflight.py      38      1    97%   80
src\risu\transport.py      82      4    95%   113, 155-156, 178
-----------------------------------------------------
TOTAL                     365     45    88%
======================= 73 passed in 395.35s (0:06:35) ========================
```

NOT READY: while it ran, the committee's second look asked for one more change. Decided by the master under the
user's advance acceptance of 2026-12-22:

| Finding | Decision |
|---|---|
| Which content of Basalt's process record is valid | Fixed: a regular, non-empty file whose whole content is one positive number, read as v0.1.0 read it. Two more cases in the test of row 12 |
| Local path in the recorded output; wording about T-0007 and in the security report | Corrected |
| The test of the forced end would also pass if the script sent SIGCONT instead of SIGKILL | Known limit, not changed: not a realistic mistake |
| Review of this change | The committee looks at this small difference only |

### 2026-12-23 — final gate on 303e750

Released by the master for `303e75014c1495b8243138625366327bf55d5b71`; the tree was clean and contained `main` at
`e0a6bc9d44edc44741f765470eb1233df91a6ccd`. Run once, one test after the other:

```bash
uv run pytest --cov=risu --cov-report=term-missing
```

Exit status 0. Output, complete except that `<repo>` replaces the local path:

```text
============================= test session starts =============================
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
rootdir: <repo>
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, xdist-3.9.0
collected 73 items

tests\test_basalt.py .....                                               [  6%]
tests\test_cli.py ...............                                        [ 27%]
tests\test_core.py ..                                                    [ 30%]
tests\test_coverage.py .                                                 [ 31%]
tests\test_deployment.py ...                                             [ 35%]
tests\test_limits.py ...................                                 [ 61%]
tests\test_parse.py .........                                            [ 73%]
tests\test_remote_script.py ...                                          [ 78%]
tests\test_shortened_limits.py .....                                     [ 84%]
tests\test_transport.py .......                                          [ 94%]
tests\test_v010.py ....                                                  [100%]

=============================== tests coverage ================================
______________ coverage: platform win32, python 3.14.11-final-0 _______________

Name                    Stmts   Miss  Cover   Missing
-----------------------------------------------------
src\risu\__init__.py        0      0   100%
src\risu\cli.py           162     20    88%   49-50, 160, 175, 210, 224-229, 278, 284, 290, 296, 303-306, 311
src\risu\deploy.py         83     20    76%   41, 69, 71, 77, 84, 91, 93, 98, 100, 102, 127, 152, 178-190
src\risu\preflight.py      38      1    97%   80
src\risu\transport.py      82      4    95%   113, 155-156, 178
-----------------------------------------------------
TOTAL                     365     45    88%
======================= 73 passed in 401.22s (0:06:41) ========================
```

HEAD and tree were unchanged afterwards and no test container was left. The coverage report above holds these
numbers. Only this ticket file changes after the gated commit.

READY TO MERGE at 303e75014c1495b8243138625366327bf55d5b71

### 2026-12-23 — merged

Merged into the local `main` at dd50d6c with `--no-ff`; not pushed. The user authorised local merges for T-0001 to
T-0009 on the condition of a review against the global context and a committee of several models. The committee
(Claude, Codex, Gemini) looked at 29b434e, a7d58dc and 303e750; its findings on the first two were corrected, and
all three members agreed to 303e750.
