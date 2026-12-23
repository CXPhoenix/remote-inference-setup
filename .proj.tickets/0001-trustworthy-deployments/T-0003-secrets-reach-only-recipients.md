---
id: T-0003
title: "Keys and the Hugging Face token reach only their recipients"
epic: 0001-trustworthy-deployments
status: review
blocked_by: [T-0001]
---

## Context

A Hugging Face token serves one download, and keys belong in no process's arguments.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

No process on the Remote Host has an API Key or the internal key in its arguments. `HF_TOKEN` exists only in
the download step and the RISU processes that hand it over. RISU's loopback requests ignore proxy settings.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [ ] AC-46
- [ ] AC-48
- [ ] AC-49
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 8: 9, 11; section 9: 1, 2, 3,
4.

### Settled in this ticket

These fill gaps of the spec.

- Looking up which commit a revision points to is part of the download step.
- Files that hold a key are readable by root only.
- Tests inspect every process during installation steps as well as during requests and downloads.

## 給使用者（zh-TW）

**這張票做什麼：** 確保 API Key 不出現在程序參數中，Hugging Face token 只交給下載模型的步驟。

**做完之後：** 三種引擎部署期間和執行期間，都查不到不該有 Key 或 token 的程序。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges after T-0002 and before T-0004.

### 2026-12-23 — test plan table

Decided by the master under the user's advance acceptance of 2026-12-22, after a review by a fresh challenger
and Codex. The user has not reviewed this table.

Every row runs the installed `risu` against an sshd container (`tests/test_secrets.py`). E3 is llama.cpp, vLLM
and Basalt. Two ways of looking: the **exec record** follows every process below PID 1 with ptrace and notes the
arguments and environment of each exec; the **snapshot** reads all of `/proc` while a reply or a download is
held back and while the services run.

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 0 | Test tool: exec record | Every exec is noted and the followed program behaves as before. Misses a process that never calls exec; its arguments are its parent's | 2 | supports AC-46, AC-49 | very short process; program with threads; several execs in a row; exit status; end by SIGTERM |
| 1 | CLI, processes | `deploy`, `preflight`, `verify`, `status`, `key`, `switch`, `restart`, `stop`: no argument contains the API Key or the internal key. Misses worker processes of a real engine | E3, local model | AC-46 | reply held back; vLLM supervisor and its child; the two vLLM keys are read, not empty and different |
| 2 | CLI, processes, model repository | Private repository: only RISU's scripts and the download process have the token; installation steps, checks and services do not; no argument, output or file has it | E3 | AC-49 | download held back; look-up of the commit; `--revision`; `switch`; `restart`; token with a line end |
| 3 | CLI, output | A model repository refuses the token and repeats it in its error: exit 1, output and files are free of it | E3; llama.cpp as a `switch` | AC-49 | the healthy Deployment keeps answering |
| 4 | CLI, processes | The Remote Host's own environment has a token under either name: the download works, and only the download step and RISU's scripts for it have the token. The shells the host starts before RISU has control are exempt | 3 | AC-49 | only `HF_TOKEN`; only `HUGGING_FACE_HUB_TOKEN`; both plus the Operator's, which wins; `prepare`, `preflight`, `key`, upload |
| 5 | CLI, recording proxy | Requests to loopback go there directly. Positive control first: the recorder sees a plain and a diverted curl | the containers of row 1 | AC-48 | proxy variables and `~/.curlrc` (`proxy`, `connect-to`) together |
| 6 | CLI, files | Every file that holds a key belongs to root with mode 600 and an ordinary user cannot read it | the containers of row 1; one failed deployment (vLLM) | ticket, "Settled" | permissions widened before `restart`; a missing expected file is an error |
| 7 | CLI, v0.1.0 fixture | `deploy` with the same options and a token, then `restart`: the services have no token, no argument has a key, the API Key is unchanged; `status`, `verify` and `stop` work | E3 | AC-46, AC-49; ticket, criterion 4 | upgrade |

Decisions, on the same authority:

1. The exec record is used only where no time is measured and no way of ending is judged; those containers get
   `--cap-add SYS_PTRACE`. The record leaves through stdout. A marker command ends it, the tracer must still be
   alive, and a process that could not be read is an error.
2. The Operator gives a token as `HF_TOKEN`, as before. The Remote Host's own environment may have it as `HF_TOKEN`
   or `HUGGING_FACE_HUB_TOKEN`; both names are treated alike there. Order: the Operator's, the host's `HF_TOKEN`,
   the host's `HUGGING_FACE_HUB_TOKEN`; it is handed to the download as `HF_TOKEN`. The upload command and the script of `risu key` begin by unsetting both.
3. `ENV_PRELUDE` takes both names out of the environment; `run_action` puts them back only for `deploy` and
   `switch`.
4. Basalt: the token goes through stdin to the Python inside `uv tool run`, which then becomes the download by a
   real `exec`. uv has the token neither in its arguments nor in its environment. Without a token the variable is
   not set.
5. The one `manager.py` process that downloads gets the token and takes it out of `os.environ` before it starts
   anything. `/proc/<pid>/environ` of that process shows it until the process ends; AC-49 allows this for the
   RISU processes that hand the token on.
6. The file of the internal vLLM key gets mode 600 whenever it is read, like the API Key.
7. Whether a running service process meets AC-49 before a `deploy` with equal settings belongs to AC-05
   (T-0016, T-0017).
8. Blanks and line ends around the token are removed. Requests to loopback use
   `curl -q --noproxy '*'`, with the key from a pipe through `-K -`; downloads keep the host's proxy settings.

Measured before the first test: with the pinned uv 0.14.0, `uv tool run --from huggingface-hub python` finds
`hf`, passes on stdin and the exit status, and does the same with `UV_NO_CACHE=1`.

### 2026-12-23 — coverage report table (stage 5)

Commit da849c1, clean tree: `uv run pytest -n 2 --durations=15 --cov=risu --cov-report=term-missing`, exit 0,
90 passed in 430.43 s, no warnings. Total for `src/risu`: 91 % (368 statements, 34 missed). The final gate runs
again without `-n`.

| Seam | Tests | Measured coverage | Acceptance criterion | Uncovered, and why |
|---|---|---|---|---|
| Exec record (row 0) | `test_exec_record.py`, 1 | none: runs in the container | supports AC-46, AC-49 | A process that never calls exec; empty arguments are dropped |
| Arguments of every process (row 1) | `test_keys_reach_only_their_recipients`, 3 engines | `deploy.py` 85 %, `cli.py` 90 %; the remote scripts have no number | AC-46 | Worker processes of a real engine: the stand-ins have none |
| Loopback requests (row 5) | the same 3 | as above | AC-48 | Nginx as Gateway, which the CLI does not offer |
| Files that hold a key (row 6) | the same 3; `test_a_failed_vllm_deployment_leaves_its_key_files_to_root_only` | as above | ticket, "Settled" | The life of a temporary file while it is written: umask 077 covers it, no test watches it |
| Token of the Operator (row 2) | `test_the_token_reaches_only_the_download_step`, 3 engines | `deploy.py` as above | AC-49 | A model that needs several files at once from the real Hugging Face Hub |
| Token of the Remote Host (row 4) | `test_the_hosts_own_token_reaches_only_the_download_step`, 3 cases | `preflight.py` 97 %, `transport.py` 95 % | AC-49 | `prepare` for llama.cpp, see below |
| Refused token (row 3) | `test_a_refused_token_is_not_shown`, 3 engines | as above | AC-49 | A token with a blank or control character inside, which both scripts refuse, has no test |
| v0.1.0 upgrade (row 7) | `test_a_v010_deployment_keeps_working_and_its_services_have_no_token`, 3 engines | as above | AC-46, AC-49; criterion 4 | `switch` on a v0.1.0 Deployment |

- Missed lines: `cli.py` 49-50, 160, 175, 210, 228-229, 278, 284, 290, 296, 303-306, 311; `deploy.py` 41, 69, 71,
  77, 84, 99, 101, 103, 128, 156, 185-188; `preflight.py` 82; `transport.py` 116, 158-159, 181. None of them was
  added by this ticket.
- Installation steps the containers never reach: the uv installer, the Basalt archive, the CUDA library, the
  private glibc for older hosts, and `prepare` for llama.cpp. They get their environment from the same shells as
  the steps that were seen; that is read from the code, not measured.
- `manager.py` takes the token out of its own environment and also starts its children with a cleaned one. The
  tests cannot tell the two apart, so the first has no test of its own.
- Basalt asks the model repository for the file only; there is no separate look-up of the commit to check.
- Rows that were green from the start were shown to fail once per mechanism by breaking the product for a moment.
