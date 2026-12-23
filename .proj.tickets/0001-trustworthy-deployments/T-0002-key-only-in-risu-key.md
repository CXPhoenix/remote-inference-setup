---
id: T-0002
title: "Only `risu key` shows an API Key"
epic: 0001-trustworthy-deployments
status: done
blocked_by: [T-0001]
---

## Context

The Operator decides when an API Key appears on screen, and text from a Remote Host must be harmless to the
terminal.

Terms and criteria: [spec](../../.proj.specs/0001-trustworthy-deployments/spec.en.md),
[matrix](../../.proj.specs/0001-trustworthy-deployments/traceability.md).

## Deliverable

No command other than `risu key` prints an API Key or the internal key. `deploy` and `switch` name `risu
key` when they finish. All remote text that RISU prints is free of control characters.

## Acceptance criteria

Brackets name the part of a criterion that this ticket delivers; other tickets deliver the rest.

- [x] AC-42
- [x] AC-43
- [x] AC-50
- [x] AC-45 (`risu key` with an unusable key file)
- [x] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

Matrix rows (counted from the top of each section, header excluded): section 1: 60, 65, 66; section 8: 1;
section 9: 5, 6.

### Settled in this ticket

These fill gaps of the spec.

- `risu key` checks on the Operator's computer that the value has the form of a key before it prints it.
- This ticket owns the one definition of a usable key file; T-0020 replaces unusable ones.
- `restart` is covered like `deploy` and `switch`. Removing control characters leaves no visible rest of an
  escape sequence.

### Approved differences from the spec

Where they differ from the spec, these apply.

- **D5** Spaces, tabs and line ends before and after the key in the key file are ignored. The Gateway, the
  Inference Engine and `risu key` all use the trimmed value, and the file stays as it is. More than one line
  with content is unusable.

## 給使用者（zh-TW）

**這張票做什麼：** 讓 API Key 只在執行 `risu key` 時出現，並清掉遠端文字中會影響終端機的控制字元。

**做完之後：** 投影螢幕時執行 `deploy`、`switch`、`restart` 都不會看到 Key；完成訊息會提醒用 `risu key` 取得。

**你會注意到的改變：**

- Key 檔的內容不能用或讀不到時，`deploy`、`switch`、`restart` 會先停下並說明，不影響正在執行的服務。自動補新 Key 由 T-0020 完成。
- Basalt 的 Key 檔不存在或是空的時，仍像 v0.1.0 一樣建立新 Key，並提醒先前發出的 Key 失效。
- 自己手寫、含英數字、`-`、`_` 以外字元的 Basalt Key，v0.1.0 能用，之後會被拒絕。
- 遠端主機上多一份引擎專用的 Key 副本（`secrets/engine-api-key.txt`，只有 root 能讀），`risu stop` 會移除它。

**和 spec 不同、你已同意的地方：**

- Key 檔頭尾的空白和換行不算錯。

## Comments

### 2026-12-22 — breakdown approved

The user approved the breakdown of the epic into 28 tickets and the differences D1 to D6 in the master
session, after two rounds of review by an independent challenger and Codex. The corrections of the second
round were applied without a third review.

Merges first of T-0002, T-0003 and T-0004, which change the same scripts.

### 2026-12-23 — additions after T-0001

Decided by the master under the user's advance acceptance of 2026-12-22, from the reviews of T-0001: the
last item under "Settled in this ticket". No criterion and no dependency changed.

### 2026-12-23 — test plan, approved

Decided by the master under the user's advance acceptance of 2026-12-22, after a review by an independent
challenger and Codex, and reduced on the same day after a lean review under the user's rule of 2026-12-23 (smallest
complete change; a rare state only where a teacher can realistically meet it or a key, token or data is at risk; one
test per mechanism). This is the reduced version. The user has not reviewed the plan personally and can reverse it.

"Container" means one container per test, removed when the test ends. "No key in the output" means that stdout and
stderr contain no run of 12 characters of the key, its generated prefix not counted. "Both scripts" are the one for
llama.cpp and vLLM and the one for Basalt.

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 1 | Function that cleans remote text, no container | Control characters and whole escape sequences go, visible text stays. Misses whether every output path uses it; rows 2 and 3 show that. | Stream form and single-value form | AC-50; matrix 9, rows 5 and 6 | Every C0 and C1 character and DEL; CSI, OSC, DCS, APC, PM, SOS, two-character and character-set sequences; a sequence split at every position between two chunks; one that never ends hides at most the rest of its line; Chinese text stays; joined emoji are split into their parts, because U+200D is in category Cf. In a single value newline, carriage return and tab become a space |
| 2 | CLI, container whose login shell prints coloured text | The real paths clean their text | `preflight` (script failure, a check detail) and `status` without a Deployment; unknown status and wrong number of fields in the parser, no container | AC-50; matrix 9, rows 5 and 6 | No control character and no visible rest of a sequence, also not in escaped form; a detail with tab, carriage return and U+202E stays one line; a sequence split over several writes; one open on stdout while stderr writes |
| 3 | CLI against an SSH server inside the test process, no container | Errors that carry text of the server are cleaned and stay one line | Connection, authentication and host key errors, and a failed upload | AC-50 (connection error) | The server's text contains colour, carriage return and newline; exit 2 and the message of each branch |
| 4 | CLI, container with saved settings and key file written by the test | `risu key` prints the key and nothing else, or says why not. Misses whether the services accept the value; row 8 shows that. | Usable content for both engine families, the rest for one; with and without `--engine` | AC-43, AC-45 (`risu key`); D5; matrix 1, rows 60, 65 and 66 | stdout compared exactly. Usable: final newline, blanks and CRLF around it, no `sk-`. Unusable (exit 1, empty stdout, names `risu restart`, shows nothing of the content): missing, empty, two lines, another character, BOM, a folder. Read error: exit 1 and its own message. No saved settings, key file absent or present, other family deployed: exit 1, "no Deployment". Login text on stdout: still only the key. A broken answer: exit 2, empty stdout |
| 5 | CLI, container (existing first-deployment test) | A first `deploy` shows no key and says how to get it | llama.cpp, vLLM, Basalt | AC-42; matrix 8, row 1 | Neither the API Key nor the internal key in the output of `deploy`, `status`, `preflight` after the deployment, and `stop`; the `risu key` command in the completion message works. One assertion in the existing test of `tunnel` |
| 6 | CLI, container with a v0.1.0 Deployment | The commands of this version work on it, show no key and leave it as it was | llama.cpp, vLLM, Basalt: `status`, `verify`, `key`, `deploy` with equal settings, `restart`, `switch`, a failing `switch`, `stop`, `key` | AC-42; "a healthy v0.1.0 Deployment keeps working"; matrix 8, row 1 | Key file byte-identical after every step; Gateway accepts the key after `restart` and `switch`; working `risu key` command after `deploy`, `switch` and `restart`; a model path that contains the key (vLLM: also the internal key, of the shortest length the script accepts) is shown without it, where the model exists (llama.cpp, vLLM) and where it does not; the path contains U+202E |
| 7 | CLI, container | Text from logs and replies shows no key and stays useful | Basalt, one test: a reply without `choices`, then an engine that ends while loading | AC-42 (failure) | A key without `sk-`, an earlier generated key, and a key across the position where the reply is shortened; the reason for the failure is still shown |
| 8 | CLI, container | Gateway, engine and `risu key` use the same trimmed value; an unusable file changes nothing | llama.cpp, vLLM and Basalt for the trimmed value; llama.cpp and Basalt for the unusable file | D5; AC-42; AC-43 | A key of digits with CRLF, blanks and an empty first line around it: `restart` succeeds and leaves the file as it is; Gateway and engine port answer 200 to the trimmed value and 401 without a key, to a wrong key and to the value before the change; vLLM's engine port refuses the API Key. Every file under `/workspace` that contains the key is an expected one, owned by root, mode 600; after `stop` the engine's copy is gone. Unusable file (two lines, another character, a folder, a read error): `verify`, `restart` and `switch` exit 1 with one message that names the key file, without a chat request or a download; process ids, key file, saved settings and Gateway configuration unchanged; services still accept the key they started with. In llama.cpp, `deploy` with equal settings leaves the engine's process alone while the key is the same, and brings the services to the new key when the file was changed. A new key for an existing Basalt Deployment without a key file is announced |

Changes in the test base: the llama.cpp and Basalt stand-ins read the key file as their pinned sources do (llama.cpp
b12864 `common/arg.cpp`, Basalt v0.10.0 `serve/security.py`); two stand-in behaviours, one that writes a text to the
log and ends while loading, one that answers a chat request with a given text. `tests/ssh_host/` does not change.

Decisions:

1. **Usable key file.** A regular file, links followed, whose bytes are spaces, tabs, CR or LF, then one or more of
   `A-Z a-z 0-9 - _`, then spaces, tabs, CR or LF. Other things than regular files are not opened. A read error is a
   separate outcome. The three implementations (Operator's computer, Bash, Python) use the same definition.
2. **Form of the key.** The script for llama.cpp and vLLM accepts every usable key instead of only generated ones. The
   class roster and the internal key keep their rules. The engine's own port gets a wrong key that has nothing to do with
   the valid one; only the Gateway also gets one that differs from it by one character.
3. **What the engine reads.** llama.cpp and Basalt read a copy with the trimmed value, `secrets/engine-api-key.txt`,
   mode 600, written at every start of the engine and removed by `stop`. An engine is not started if the copy cannot be
   written. vLLM needs none.
4. **Until T-0020.** `deploy`, `switch` and `restart` check the key file before a download and before they change a
   service. A file that is unusable but not empty, or cannot be read, makes them exit 1 with nothing changed. A missing or
   empty file is treated as in v0.1.0; when Basalt has saved settings and creates a key, it says that keys handed out
   earlier are no longer valid and names `risu key`. Basalt reads the file once more after the download, so the services
   and `risu key` use the same value.
5. **Who cleans, who hides.** The CLI cleans all remote text of control characters, escape sequences and category Cf (more
   than AC-50 asks). Both scripts print a line with a value from outside through one function: one line, keys hidden, then
   shortened. Log excerpts and the output of `caddy validate` go through the same hiding.
6. **Commands in messages.** `deploy` and `switch` name `risu key` with the host options and the engine they used. `restart`,
   and the hint of `risu key` to `risu restart`, name the engine if it was given.

Behaviour change for the release note: a key written by hand for Basalt that contains other characters than those of
decision 1 (a dot, for example) worked in v0.1.0. Now `risu key`, `verify`, `deploy`, `switch` and `restart` refuse it.

Limits of hiding keys in messages:

- Hidden are the present API Key and every key of the form RISU generates, where they stand whole: `sk-` and at least 32
  more characters in the script for llama.cpp and vLLM (the shortest internal key it accepts), at least 40 in the one for
  Basalt. An earlier key that was written by hand cannot be known.
- A very short key hides the same letters everywhere, which makes messages hard to read.
- In a path, `sk-` followed by 32 or more such characters is hidden too, for example in `disk-<uuid>`. That only makes the
  message harder to read.

Known gaps:

- No test: hiding in the output of `caddy validate` and in the excerpt of the Gateway's log (the real Caddy wrote no key
  there), the copy that cannot be written, a key file changed during a download, and `curl` ignoring the host's
  configuration file.
- No test: the engine's copy of the key when a failed change returns to the earlier model; T-0016 and T-0018.
- If the key file was changed and a `switch` then fails after the services were stopped, Gateway and Inference Engine can
  hold different keys after the return to the earlier model; `risu restart` settles it. Known from reading the code, not
  measured. T-0018.
- A Deployment made by v0.1.0 and not yet restarted by this version has no copy of the key, so `deploy` with equal
  settings does not notice a changed key file there; `risu restart` does.
- Output of third-party installers and tools is cleaned of control characters but not searched for keys. They are not
  given one, except `curl`, which makes the requests of `verify` (T-0003).
- The paths of programs that `preflight` shows are not searched for keys.
- The last answer that `verify` stores on the Remote Host, readable by root only as in v0.1.0, is not searched for keys.
- Nginx and the class roster cannot be reached through the CLI.
- How the real engines read the file is taken from their pinned sources; no real engine was run.
- Until T-0020, `risu key` names `risu restart` for a file that `restart` cannot repair yet.

### 2026-12-23 — implementation done, coverage report

`uv run pytest -n 4 --cov=risu --cov-report=term-missing --durations=15` on the tree of the commit that adds this
version (038154d): exit status 0, 211 passed in 4 min 15 s. After the review of that commit one condition and its test
were added and one test removed; the affected tests were run again. The final gate runs everything, without `-n`.

| Seam | Tests | Measured coverage | Acceptance criterion | Uncovered, and why |
|---|---|---|---|---|
| Function that cleans remote text (row 1) | `test_terminal.py`, 115 | `terminal.py` 100% | AC-50 | — |
| CLI against a container and against an SSH server in the test process (rows 2, 3) | `test_remote_text.py`, 7; `test_parse.py`, 9 | `preflight.py` 100%, `transport.py` 98%, `cli.py` 91% | AC-50 | `cli.py` 159 and 209 (a script asks the terminal), 174 (a check is missing from the report), 303 (local SSH settings unusable), 318-319 (Ctrl+C outside `tunnel`), 49-50 and 324 (not installed, run as a module); `transport.py` 113 and 178 (local settings; connection lost without an exit status) |
| `risu key` (row 4) | `test_key.py`, 5 | `deploy.py` 82%; `read_key` completely | AC-43, AC-45 (`risu key`), D5 | — |
| First `deploy` (row 5) | `test_deployment.py`, 3; `tunnel` in `test_basalt.py` | Python as above; the remote scripts are not measured | AC-42 | `prepare` (`cli.py` 223-228, `deploy.py` 219-231): no test runs it; T-0006 brings its tests |
| v0.1.0 Deployment (row 6) | `test_v010.py`, 3 of 7 | as above | AC-42, "a healthy v0.1.0 Deployment keeps working" | — |
| Logs and replies (row 7) | `test_key.py`, 1 | remote script, not measured | AC-42 | See "Known gaps" |
| Same trimmed value, unusable file (row 8) | `test_key.py`, 6 | remote scripts, not measured | D5, AC-42, AC-43 | `deploy` with an unusable file (same check as `restart` and `switch`); a missing or empty key file with llama.cpp and vLLM |
| Options of `deploy` and `switch`, checks of arguments (not part of this ticket) | — | `deploy.py` 42, 70, 72, 78, 85, 92, 94, 99, 101, 103, 142 | — | As in T-0001 |

Mechanisms shown to be guarded, by breaking the product once and seeing the test fail: a state per output stream, one
line for errors of the server, clean parser messages, hiding in both scripts, hiding before shortening, hiding in the log
excerpt, the key file left as it is, and the check before a download.

One-off check: the Caddyfile written for a generated key is byte-identical to the one the version before wrote (1355
bytes, same SHA-256); compared on commit 31f5352, and that part of the script is again written as it was before.

### 2026-12-23 — review, security review and reduction

Reviewed: `579f3d5..31f5352`, by independent reviewers for standards, requirements, old against new behaviour and
security, and one more for false positives. No high-severity finding; three confirmed security findings of low severity.
Security report: [security-T-0002.md](../../.proj.specs/0001-trustworthy-deployments/review/security-T-0002.md).
After that a lean review of the same change. Decided by the master under the user's advance acceptance of 2026-12-22. The
ids are those of the reviewers' reports, which are not committed; the text of each row stands on its own.

| Finding | Decision |
|---|---|
| Basalt used the value of the key file from before the download (S-02, F2, R-1) | Fixed |
| Errors that carry text of the SSH server stay one line (S-01, F8, A15) | Fixed |
| Loopback requests of the Basalt script ignore the host's `curl` configuration file (S-12) | Fixed |
| The `risu key` command in the completion message must work when both engine families have a Deployment (F1, R-14) | Fixed: `deploy` and `switch` always name the engine |
| Order and completeness of cleaning and hiding in the scripts (S-03 to S-06, S-14, F3 to F5, F9, R-2, R-4, R-5) | Settled by reducing: the scripts only hide, the CLI cleans |
| Wrong keys sent by `verify` (S-09, F11) | Fixed: the engine's port gets a fixed text |
| Preflight header after other text on the line (R-3) | Fixed: lines are split as before |
| The settings were saved before the engine's copy was written (R-11) | Fixed |
| Tests that could not fail or were missing an assertion (A1, A4, A7, A8, T3, T4) | Fixed or removed |
| Second reading of the key file by the llama.cpp start (S-10, F10, R-10); a copy that cannot be removed (R-9); wording of some messages (R-6 to R-8, F6); path in the answer of `risu key` (S-11); missing cases (T1, T2, T5, T6) | Left: states nobody meets in practice, or covered by the same check |
| Only whole keys are hidden, short keys, invisible characters outside category Cf (S-07, S-08, S-15) | Not defects: decided design or allowed by AC-50 |
| Leftover temporary files in root's own folders (S-13) | Not a defect |
| R-13, M-5 | T-0005 |
| M-1, M-2 | T-0003 and T-0007 |
| M-3 | Not part of this ticket; noted by the master |
| Quoting of printed commands for `cmd.exe` (F12) | Noted by the master for later |
| Texts (A2, A3, A5, A6, A9, A12, A13) | Corrected |
| Approval by the master instead of the user (A14) | Unchanged: rests on the user's advance acceptance, recorded here |
| Structure and names (A11, B1 to B13) | Unchanged where the reduction did not remove them |

The reduction took this ticket from 387 to 292 added lines in the product and README, from 1142 to 800 in the tests, and
from 34 to 18 test cases that start a container. Left for later, noted by the lean review: a shorter cleaner in
`terminal.py` with fewer test variants, and one v0.1.0 deployment per engine instead of two.

### 2026-12-23 — review of the final change

Reviewed: `579f3d5..038154d`, by one new independent reviewer for requirements, security and size. No high-severity
finding, no path found on which a key reaches the output of another command than `risu key`. Decided by the master under
the user's advance acceptance of 2026-12-22:

| Finding | Decision |
|---|---|
| llama.cpp: `deploy` with equal settings after the key file was changed (F1) | Fixed: the engine is restarted when its copy differs from the key file. Test in row 8, first seen to fail |
| Rows about other tickets (F2) | Reduced to the ticket numbers |
| Security report (F3) | Committed with this version |
| Return to the earlier model (F4) | Known gap |
| Two inaccurate sentences (F5) | Corrected |
| Quoting for `cmd.exe` (F6) | Not in this ticket |
| A test that proved nothing (F7) | Removed |
| Further tidying of about 20 lines | Not done |

### 2026-12-23 — end-to-end check

Surface: the installed `risu` on Windows against one sshd container per engine, on the merge with `main` (cc713bf); the
real Caddy, stand-ins for the engines and the model hub, a login shell that prints coloured text. 3 passed, exit status 0.

For llama.cpp, vLLM and Basalt: `preflight`, `deploy` from the hub, `key`, `status`, `verify`, `restart`, a chat request
from the Operator's computer through `tunnel` (200 with the key, 401 without one and with a wrong one), `switch` to a local
model, a `switch` to a missing model (exit status 1, the services still pass `verify`), `stop`, `key`. The output of
all commands but `key` contained no key, no internal key and no control character; `key` printed the stored key only; the
key file was unchanged.

Not covered: real engines, a real GPU host, macOS and Linux as the Operator's computer.

### 2026-12-23 — first final gate and committee

`uv run pytest --cov=risu --cov-report=term-missing` on 020c0b1da89803a748696a249b5b807778c15d24, released by the master:
exit status 0, 210 passed in 13 min 8 s, coverage 92%. The committee of three models reviewed the same commit; two agreed,
one agreed with changes. Because the changes below touch product code, the gate runs again. Decided by the master under
the user's advance acceptance of 2026-12-22:

| Point | Decision |
|---|---|
| Shortest key that the script for llama.cpp and vLLM hides by its form | 32 characters after `sk-` again, as in v0.1.0. Test in row 6 (vLLM), first seen to fail |
| The Basalt script reads the key file by the same ASCII definition whatever the language settings of the host | Fixed. Checked once, only the comparison itself: Bash 5.0 (`ubuntu:20.04`) and 5.2 (`ubuntu:24.04`) with `en_US.UTF-8` |
| A missing or empty key file of Basalt, in the part for the user | Added |
| Paths shown by `preflight`; the stored answer of `verify` | Not changed, known gaps: the first needs a key written into a folder name, the second is as in v0.1.0 with the permissions of the key file |
| Order of joining lines and cleaning in a single value of the CLI | Not changed: at most less text is shown, no control character stays |

### 2026-12-23 — final gate

Released by the master for deb1fdff720c461f9bb58425f46b8c62bbda337f, which contains `main` at eb06bdd; clean tree before
and after. Command: `uv run pytest --cov=risu --cov-report=term-missing`. Exit status 0.

```text
platform win32 -- Python 3.14.11, pytest-9.2.0, pluggy-1.7.0
collected 210 items

Name                    Stmts   Miss  Cover   Missing
-----------------------------------------------------
src\risu\__init__.py        0      0   100%
src\risu\cli.py           176     15    91%   49-50, 159, 174, 209, 223-228, 303, 318-319, 324
src\risu\deploy.py        105     19    82%   42, 70, 72, 78, 85, 92, 94, 99, 101, 103, 142, 219-231
src\risu\preflight.py      39      0   100%
src\risu\terminal.py       53      0   100%
src\risu\transport.py      82      2    98%   113, 178
-----------------------------------------------------
TOTAL                     455     36    92%
======================= 210 passed in 785.28s (0:13:05) =======================
```

The figures and line numbers equal those of the coverage report table above, which therefore stands. All five acceptance
criteria are checked for llama.cpp, vLLM and Basalt within the parts this ticket delivers; what the tests do not cover is
listed under "Known gaps".

READY TO MERGE at deb1fdff720c461f9bb58425f46b8c62bbda337f

### 2026-12-23 — merged

Merged into the local `main` at e89d17d with `--no-ff`; not pushed. The user authorised local merges for T-0001 to
T-0009 on the condition of a review against the global context and a committee of several models. The committee
(Claude, Codex, Gemini) looked at 020c0b1: two agreed, one agreed after changes; that member then read the correction in
deb1fdf and agreed. On `main` after the merge, `uv run pytest -n 4`: exit status 0, 210 passed in 3 min 49 s.
