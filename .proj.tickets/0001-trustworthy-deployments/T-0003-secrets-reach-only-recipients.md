---
id: T-0003
title: "Keys and the Hugging Face token reach only their recipients"
epic: 0001-trustworthy-deployments
status: done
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

- [x] AC-46
- [x] AC-48
- [x] AC-49
- [x] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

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

Decided by the master under the user's advance acceptance of 2026-12-22 (「中間所有都接受你的建議，按照你的建議處理」, said
in the master session about this batch), after a review by a fresh challenger and Codex. The user has not
reviewed this table.

Rows 1 to 7 run the installed `risu` against an sshd container (`tests/test_secrets.py`); row 0 tests the tool
itself with `SshTransport` (`tests/test_exec_record.py`). E3 is llama.cpp, vLLM and Basalt. Two ways of looking:
the **exec record** follows every process that sshd starts after the record began, with ptrace, and notes the
arguments and environment of each exec; the **snapshot** reads all of `/proc` while a reply or a download is
held back and while the services run.

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 0 | Test tool: exec record | Every exec is noted and the followed program behaves as before. Misses a process that never calls exec; its arguments are its parent's | 1 | supports AC-46, AC-49 | very short process; program with threads; several execs in a row; exit status; end by SIGTERM |
| 1 | CLI, processes | `deploy`, `preflight`, `verify`, `status`, `key`, `switch`, `restart`, `stop`: no argument contains the API Key or the internal key. Misses worker processes of a real engine | E3, local model | AC-46 | reply held back; vLLM supervisor and its child; the two vLLM keys are read, not empty and different; a key given as `--name` is refused before connecting, exit 2, and not repeated (`tests/test_cli.py`) |
| 2 | CLI, processes, model repository | Private repository: only RISU's scripts and the download process have the token; installation steps, checks and services do not; no argument, output or file has it | E3 | AC-49 | download held back; look-up of the commit; `switch --revision`; `restart`; token with line ends |
| 3 | CLI, output | A token with a blank inside, and one that the model repository refuses and repeats in its error: exit 1, a clear message, output and files are free of it | in the containers of row 2 | AC-49 | the same Deployment then succeeds with the right token |
| 4 | CLI, processes | The Remote Host's own environment has a token under either name: the download works, and only the download step and RISU's scripts for it have the token. The shells the host starts before RISU has control are exempt | 2 (llama.cpp, Basalt) | AC-49 | both names, `HF_TOKEN` first; only `HUGGING_FACE_HUB_TOKEN`; the Operator's token wins; a local model; `prepare`, `preflight`, `key`, upload |
| 5 | CLI, proxy settings | Requests to loopback go there directly: proxy variables and `~/.curlrc` point to a port where nobody listens, and every command succeeds. Positive control first: only the direct curl gets through | the containers of row 1 | AC-48 | proxy variables and `~/.curlrc` (`proxy`, `connect-to`) together |
| 6 | CLI, files | Every file that holds a key belongs to root with mode 600 | the containers of row 1 | ticket, "Settled" | after `switch` and `restart`; a missing expected file is an error |
| 7 | CLI, v0.1.0 fixture | One test per engine for T-0001, T-0002 and this ticket (`tests/test_v010.py`): the commands work and keep the API Key; after `deploy` with the same options and a token, and after `restart`, the services have no token | E3 | AC-49; ticket, criterion 4 | upgrade; the shortest internal key |

Decisions, on the same authority:

1. The exec record is used only where no time is measured and no way of ending is judged; those containers get
   `--cap-add SYS_PTRACE`. The record leaves through stdout. A marker command ends it, the tracer must still be
   alive, and a process that could not be read is an error.
2. The Operator gives a token as `HF_TOKEN`, as before. The Remote Host's own environment may have it as `HF_TOKEN`
   or `HUGGING_FACE_HUB_TOKEN`; both names are treated alike there. Order: the Operator's, the host's `HF_TOKEN`,
   the host's `HUGGING_FACE_HUB_TOKEN`; it is handed to the download as `HF_TOKEN`. The upload command and the script of `risu key` begin by unsetting both.
3. `ENV_PRELUDE` takes both names out of the environment; `run_action` puts them back only for `deploy` and
   `switch` (narrowed in stage 6, P-06).
4. Basalt: the token goes through stdin to the Python inside `uv tool run`, which then becomes the download by a
   real `exec`. uv has the token neither in its arguments nor in its environment. Without a token the variable is
   not set.
5. The one `manager.py` process that downloads gets the token and takes it out of `os.environ` before it starts
   anything. `/proc/<pid>/environ` of that process shows it until the process ends; AC-49 allows this for the
   RISU processes that hand the token on.
6. The file of the internal vLLM key gets mode 600 whenever it is read, like the API Key (since stage 6, R-07: when
   its mode is wider).
7. Whether a running service process meets AC-49 before a `deploy` with equal settings belongs to AC-05
   (T-0016, T-0017).
8. Blanks and line ends around the token are removed. Basalt's requests to loopback use
   `curl -q --noproxy '*'`, with the key from a pipe through `-K -`; those of `manager.py` already use no proxy.
   Downloads are not changed in this respect.

Measured before the first test: with the pinned uv 0.14.0, `uv tool run --from huggingface-hub python` finds
`hf`, passes on stdin and the exit status, and does the same with `UV_NO_CACHE=1` (`printf given | uv tool run
--from huggingface-hub python -c "import shutil,sys; print(shutil.which('hf'), repr(sys.stdin.read())); sys.exit(7)"`
printed the path of `hf` and `'given'`, exit 7, both times).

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
  private glibc for older hosts, the download of Caddy (the archive is put there beforehand), the apt
  installation of `python3-venv`, `prepare` for llama.cpp, and what `prepare` for vLLM does after its
  installation. They get their environment from the same shells as the steps that were seen; that is read from
  the code, not measured.
- `manager.py` takes the token out of its own environment and also starts its children with a cleaned one. The
  tests cannot tell the two apart, so the first has no test of its own.
- Basalt asks the model repository for the file only; there is no separate look-up of the commit to check.
- Rows that were green from the start were shown to fail once per mechanism by breaking the product for a moment:
  row 1 (llama.cpp), row 5 (`manager.py`), row 6 (Caddyfile), row 3 (both scripts) and row 7 (Basalt).

### 2026-12-23 — stage 6, review of 2a28bcc and dispositions

Three fresh reviewers (Standards 22 findings, Spec 16, old against new behaviour 11; none high). Every
disposition is decided by the master under the user's advance acceptance of 2026-12-22; the user has not reviewed
them.

Changed in the product:

- Basalt takes its own variables that hold the token or a reply out of the environment too, so a variable of the
  same name on the Remote Host changes nothing (P-01).
- The Remote Host's token goes to the scripts only when the command names a model on Hugging Face; not for a local
  model and not for `deploy` with the saved settings (P-06). The script finds out on the Remote Host whether that
  model still has to be downloaded; only the `manager.py` that downloads gets the token.
- Without a token, Basalt downloads with the same command as before this ticket (R-02, R-04, R-05, R-09, R-11).
- Line ends are removed anywhere in a token; a token with another blank or control character inside is refused
  with exit 1 before any request to the model repository (R-03, P-14).
- Warnings that the download library prints itself are free of the token (P-05).
- The upload works when the login shell keeps the token variables read-only (R-01). Such a variable stays visible
  to the upload commands: the host set it so before RISU has control.
- The mode of the internal vLLM key is changed only when it is wider than 600 (R-07).

Changed in tests and text: P-02, P-03, P-04, P-08 (S-10), P-10 (the engine must be seen), P-11, P-12, P-13,
P-15 (S-02), S-03 to S-07, S-09, S-12, S-14, S-21; `stop` runs in every case of row 4 (part of S-20).

Left as it is:

- P-07: files belong to root and the folders are set to 700 in every run. P-09: scanning all files takes longer
  than the held download. P-16, R-05: uv versions other than 0.14.0 are not measured for a download with a token.
- R-06: a host that has only `HUGGING_FACE_HUB_TOKEN` sends it explicitly with llama.cpp and vLLM, even with
  `HF_HUB_DISABLE_IMPLICIT_TOKEN`; both names are treated alike. R-08: a `config.json` without content is not
  something RISU writes. R-10: AC-49 asks for it.
- S-01: see the test plan table. S-08, S-13: commit messages are not rewritten. S-11: the text states the
  guarantee after an upgrade only. S-15, S-17: each script has to work on its own. S-16: goes to T-0004.
  S-18, S-19, S-20, S-22: tidying of tests.

Known limits:

- When the model repository refuses a request, the Basalt download tool may use a file of the same name that is
  already on the Remote Host and report success (T-0011 stores models per commit).
- With a token, the Basalt download shows no live progress in a terminal on the Remote Host; through `risu` there
  was none before either.
- Measured with Bash 4.4.20, 5.0.17 and 5.2.21: names that are not set, trimming, hiding the token; with curl
  7.58.0 and 8.5.0: the request to loopback with the key. Not measured: Bash before 4.4, curl 7.29, login shells
  other than Bash, other uv versions.
- A token with a blank inside is covered by row 3 for the Operator's token. Without a test: a control character
  inside, a blank inside the host's own token, a script's own removal of a line end inside a token (the CLI removes
  it first), the environment of a download without a token, and that a mode narrower than 600 is left alone (R-07).

### 2026-12-23 — review of the corrections and stage 7, dispositions

A fresh reviewer compared 4b0e9a3 with 2a28bcc (14 findings, F), another listed security candidates (20, C), a
third checked them independently (4 more, N). None high. Every disposition is decided by the master under the
user's advance acceptance of 2026-12-22; the user has not reviewed them. Security report:
[security-T-0003.md](../../.proj.specs/0001-trustworthy-deployments/review/security-T-0003.md).

- Changed in the product: `verify` prints no part of the API Key whatever the key file looks like (C-04); a Remote
  Host whose shells print commands or export every variable changes nothing for the token (C-12, N-3).
- Changed in tests and text: F-01, F-05, F-06, F-07, F-09, F-11, F-12, F-13, F-14. F-08: the output of the
  measurements is kept with the session. F-10: the full run follows the merge with T-0002.
- With the merge of T-0002: N-1, N-2. C-01 stays a limit, see the merge below.
- Left as it is: F-03, F-04, C-02, C-05, C-10, C-11, C-15, C-16, C-18, C-19, C-20, N-4. Owned by other tickets or by
  the next epic: C-03, C-06 to C-09, C-13, C-14, C-17.

More known limits:

- Model settings that exist only in the Remote Host's own environment do not bring the host's token along (F-02); the
  CLI does not offer this way.
- Warnings of the download library are free of the token at its default log level (F-03).
- With dash as root's login shell and a read-only token variable, the upload fails (F-12, measured).
- uv has the token neither in its arguments nor in its environment. A uv that has to build a package from source is
  outside this promise (C-05).
- RISU itself puts no key into an argument. A path or name given by the Operator is passed on as it is, even if a key
  is a part of it; only a `--name` that as a whole looks like a key made by RISU is refused.
- A token is hidden where it appears as it is; a repository that sends back another spelling of what it received
  is outside this promise (C-01).

### 2026-12-23 — tests cut down

Decided by the master under the user's advance acceptance of 2026-12-22 and the user's rule of 2026-12-23 (hard rule
6), after a lean review: one test per mechanism, and a rare state only if a teacher can meet it or a key, a token
or data is at risk. Rows 2 to 7 of the test plan table above are changed accordingly; the product is unchanged.
The coverage report table is renewed with the final gate.

- Cut: T2 to T5, T7 to T9, T11, T12, T14, T15, T16. T6, T10, P3 and P5 followed with the merge of T-0002.
- No test any more for: the upload with a read-only token variable (R-01), a key file or folder whose mode was
  widened (R-07), the key files after a failed deployment, a Remote Host whose shells print commands or export
  every variable (C-12, N-3), `deploy` with saved settings and a host token (P-06), `switch` on a v0.1.0
  Deployment (P-11), and which revision the engine loaded (P-04). The product code for them stays.
- The shorter tests fail when the product is broken: `loopback_curl` without `--noproxy` (row 5), no hiding of the
  token (row 3), a Gateway file with mode 644 (row 6), the two host names in the other order and the host's token
  given out for a local model (row 4).

### 2026-12-23 — merge of main with T-0002 (ab2a53a), review and coverage report table

Merge commit 3649ea6. Decided by the master under the user's advance acceptance of 2026-12-22:

- Each script hides values in one place: the token joined `hide_keys`/`shown` in the Basalt script and
  `HIDDEN`/`shown()` in `manager.py` (N-1, P3). `manager.py` knows only `HF_TOKEN`; `service.sh` picks the name (P5).
- `verify` of Basalt uses the key without the blanks around it and hands it to curl through a pipe (N-2). This closes
  the gap that T-0002 lists for this ticket: no argument of any process has a key.
- The scripts hide and the CLI removes control characters afterwards, so C-01 stays a limit.
- One v0.1.0 test per engine instead of three (T6). The test of a damaged key file is gone (T10); T-0002 covers
  such files.

A fresh reviewer read ab2a53a..3649ea6: 12 findings (G), none high. The master's rule: fix what a teacher can really
meet or what lets a key, a token or data out; name the rest in one line.

- Fixed: G-06, the variables in which the Basalt script keeps a message before it is searched for secrets do not go
  into the environment. G-03, messages of the Basalt download appear at once although they are searched for secrets (measured);
  G-05, the Basalt script switches off "export every variable" (measured). None has a test of its own.
- Text: G-01, G-02, G-08 to G-12.
- Not covered: G-04, a v0.1.0 Deployment of a local model; that code did not change. Limit: G-07, a key that is
  a part of the token.

Stage 8, end to end, on commit 5fb28c4: the wheel built from it, installed in an environment of its own, against
local sshd containers. For each engine `preflight`, `deploy` with a refused and with an accepted token, `key`,
`status`, `verify`, `restart` and `stop` ended as expected with proxy settings that lead nowhere. While the services
ran, no argument had a key or the token and no environment had the token; the files with a key were root's with mode
600, no file had the token, and only `risu key` showed a key. The engines are stand-ins; no real host was used.
After it only the one name for G-06 was added to the product.

Coverage report table. Commit 3649ea6, clean tree: `uv run pytest -n 4 --durations=15 --cov=risu
--cov-report=term-missing`, exit 0, 216 passed in 402.29 s, no warnings. `src/risu`: 95 % (459 statements, 25
missed). It replaces the table of stage 5; the final gate runs again without `-n`.

| Seam | Tests | Measured coverage | Acceptance criterion | Uncovered, and why |
|---|---|---|---|---|
| Exec record (row 0) | `test_exec_record.py`, 1 | none: runs in the container | supports AC-46, AC-49 | A process that never calls exec |
| Arguments, loopback, key files (rows 1, 5, 6) | `test_keys_reach_only_their_recipients`, 3 engines | remote scripts have no number | AC-46, AC-48; "Settled" | Worker processes of a real engine; Nginx, which the CLI does not offer |
| Token of the Operator, refused tokens (rows 2, 3) | `test_the_token_reaches_only_the_download_step`, 3 engines | `deploy.py` 89 %, `cli.py` 94 % | AC-49 | The real Hugging Face Hub; uv other than 0.14.0 |
| Token of the Remote Host (row 4) | `test_the_hosts_own_token_reaches_only_the_download_step`, both scripts | `preflight.py` 100 %, `transport.py` 98 % | AC-49 | See "tests cut down" |
| v0.1.0 upgrade (row 7) | `test_the_commands_work_on_a_v010_deployment_and_keep_its_key`, 3 engines | as above | AC-49; criterion 4 | A local model (G-04) |

Missed lines: `cli.py` 49-50, 159, 174, 209, 227-228, 303, 318-319, 324; `deploy.py` 42, 70, 72, 78, 85, 101, 103,
105, 144, 226-229; `transport.py` 116, 181. None was added by this ticket. The installation steps that the
containers never reach are listed under stage 5.

### 2026-12-23 — review committee on e837c61, and its dispositions

Two votes agree, Codex agrees after changes. Decided by the master under the user's advance acceptance of
2026-12-22. The final gate on e837c61 was stopped unfinished, because the product changes.

- Changed: a `--name` that as a whole has the form of a key made by RISU is refused before connecting (AC-46), with
  one test, red first.
- Changed in text: C-05 and the limit on paths and names above; the security report.
- Not changed: `files_holding` does not look at the exit status of its search; the same search finds the key files,
  which shows that it works.
- `test_preflight_leaves_no_file_on_the_remote_host` logs in once before it compares, so it no longer depends on the
  order of the tests.

### 2026-12-23 — final gate

Released by the master. On 12ace1455fb5796f27c2691a09b52b9a5d48d19c, clean tree before and after, containing main at
ab2a53a, in sequence: `uv run pytest --cov=risu --cov-report=term-missing`, exit 0, 217 passed in 1059.92 s
(0:17:39), no warnings, nothing skipped.

| File | Statements | Missed | Coverage | Missed lines |
|---|---|---|---|---|
| `cli.py` | 176 | 11 | 94 % | 49-50, 159, 174, 209, 227-228, 303, 318-319, 324 |
| `deploy.py` | 110 | 12 | 89 % | 42, 70, 72, 78, 87, 103, 105, 107, 146, 228-231 |
| `preflight.py` | 39 | 0 | 100 % | |
| `terminal.py` | 53 | 0 | 100 % | |
| `transport.py` | 83 | 2 | 98 % | 116, 181 |
| Total | 461 | 25 | 95 % | |

The coverage report table of the merge entry holds for this commit: which test covers which criterion and what is not
covered have not changed; row 1 now includes the refused `--name`. The criteria are ticked for the parts that this
ticket delivers, verified with stand-ins for the engines and not on a real host.

READY TO MERGE at 12ace1455fb5796f27c2691a09b52b9a5d48d19c

### 2026-12-23 — merged

Merged into the local `main` at 5d8e91a with `--no-ff`; not pushed. The user authorised local merges for T-0001 to
T-0009 on the condition of a review against the global context and a committee of several models. The committee
(Claude, Codex, Gemini) looked at e837c61: two agreed, one agreed after changes and then agreed to the correction in
a0012da. On `main`, whose code and tests equal 12ace14, `uv run pytest -n 8` twice: 217 passed in 357.01 s and in
309.82 s.
