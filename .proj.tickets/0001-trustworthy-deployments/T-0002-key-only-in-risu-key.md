---
id: T-0002
title: "Only `risu key` shows an API Key"
epic: 0001-trustworthy-deployments
status: review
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

- [ ] AC-42
- [ ] AC-43
- [ ] AC-50
- [ ] AC-45 (`risu key` with an unusable key file)
- [ ] A healthy v0.1.0 Deployment of each Inference Engine keeps working.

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
challenger and Codex: the plan is approved with the changes that this version contains. The user has not reviewed
the plan personally and can reverse it.

"Container" means one container per test, removed when the test ends. "No key in the output" means that stdout and
stderr contain no run of 12 characters of the key, its generated prefix not counted. "Both scripts" are the one for
llama.cpp and vLLM and the one for Basalt.

| # | Seam | Test intent | Scope | Acceptance criterion | Boundary conditions |
|---|---|---|---|---|---|
| 1 | Function that cleans remote text, no container | Fast supplement: control characters and whole escape sequences go, visible text stays. Misses whether every output path uses it; rows 2, 3, 6 and 7 show that. | Stream form and single-value form | AC-50; matrix 9, rows 5 and 6 | Every C0 and C1 character and DEL; CSI, OSC, DCS, APC, PM, SOS, two-character and character-set sequences, 7-bit and 8-bit; a sequence split at every position between two chunks; one open on stdout while stderr writes; a sequence that never ends hides at most the rest of its line; Chinese text stays; joined emoji are split into their parts, because U+200D is in category Cf. In a single value newline, carriage return and tab become a space |
| 2 | CLI, container whose login shell prints coloured text | The real paths clean their text | `preflight` (script failure, unknown status, wrong number of fields, a check detail) and `status` without a Deployment | AC-50; matrix 9, rows 5 and 6 | No control character and no visible rest of a sequence, also not in escaped form; a detail with tab, carriage return and U+202E stays one line and does not break the report; a sequence split over several writes; readable text and exit statuses stay |
| 3 | CLI against an SSH server inside the test process, no container | Errors that carry text of the server are cleaned | Connection, authentication and host key errors, and a failed upload | AC-50 (connection error) | Exit 2 and the message of each branch; the text of the server is readable |
| 4 | CLI, container with saved settings and key file written by the test | `risu key` prints the key and nothing else, or says why not. Misses whether the services accept the value; row 8 shows that. | Both engine families, with and without `--engine` | AC-43, AC-45 (`risu key`); D5; matrix 1, rows 60, 65 and 66 | stdout compared exactly. Usable: with and without final newline, CRLF, blanks and blank lines around it, one character, no `sk-`. Unusable (exit 1, empty stdout, names `risu restart`, shows nothing of the content): missing, empty, only blanks, two lines, a space inside, another character, NUL, BOM, FF or U+3000 around it, not UTF-8, a folder, a FIFO, a dangling link. Read error (a link to a file whose reading fails for root too): exit 1 and that reason. No saved settings, key file absent or present, other family deployed: exit 1, "no Deployment". Login text on stdout, with and without final newline: still only the key. A broken answer: exit 2, empty stdout |
| 5 | CLI, container (existing first-deployment test) | A first `deploy` shows no key and says how to get it | llama.cpp, vLLM, Basalt | AC-42; matrix 8, row 1 | Neither the API Key nor the internal key in the output of `deploy`, `status`, `preflight` after the deployment, and `stop`; the `risu key` command in the completion message works. One assertion each in the existing tests of `prepare` and `tunnel`, as far as such tests exist |
| 6 | CLI, container with a v0.1.0 Deployment | The commands of this version work on it, show no key and leave it as it was | llama.cpp, vLLM, Basalt: `status`, `verify`, `key`, `deploy` with equal settings, `restart`, `switch`, a failing `switch`, `stop`, `key` | AC-42; "a healthy v0.1.0 Deployment keeps working"; matrix 8, row 1 | Key file byte-identical after every step; Gateway accepts the key after `restart` and `switch`; working `risu key` command after `switch` and `restart`; a model path that contains the key (vLLM: also the internal key) is shown without it, both where the model exists and where it does not, and in a later `status`; one path contains U+202E |
| 7 | CLI, container | Text from logs and replies shows no key and stays useful | Basalt: engine ends while loading, Gateway cannot start, reply without `choices` | AC-42 (failure); AC-50 | Present key, an earlier generated key and a key with a colour code inside it are replaced; a key across the position where the reply is shortened; a key without `sk-`; the reason for the failure is still shown |
| 8 | CLI, container | Gateway, engine and `risu key` use the same trimmed value; an unusable file changes nothing | llama.cpp, Basalt; for vLLM one `restart` with a trimmed key | D5; AC-42; AC-43 | A key of 20 digits or more with CRLF, blanks and an empty first line around it: `restart` succeeds, Gateway and engine port answer 200 to the trimmed value and 401 without a key, to a wrong key and to the value before the change; vLLM's engine port refuses the API Key. Every file under `/workspace` that contains the key is an expected one, owned by root, mode 600; after `stop` the engine's copy is gone. Unusable file, over the contents of row 4: `verify` exits 1; `restart` and `switch` exit 1 with one message that names the key file, without a chat request or a download; process ids, key file, saved settings and Gateway configuration unchanged; services still accept the key they started with. One read error. In llama.cpp also the two model paths of row 6 with a key without `sk-` |

Changes in the test base: the llama.cpp and Basalt stand-ins read the key file as their pinned sources do (llama.cpp
b12864 `common/arg.cpp`, Basalt v0.10.0 `serve/security.py`); two stand-in behaviours, one that writes a text to the
log and ends while loading, one that answers a chat request with a given text. `tests/ssh_host/` does not change.
For rows that pass from the start, it is shown once per mechanism that they can fail.

Decisions:

1. **Usable key file.** A regular file, links followed, whose bytes are spaces, tabs, CR or LF, then one or more of
   `A-Z a-z 0-9 - _`, then spaces, tabs, CR or LF. No limit on the size of the file; `risu key` transfers it with runs of
   blanks shortened, and more than 64 KiB after that counts as unusable. Other things than regular files are not
   opened. A read error is a separate outcome. The three implementations (Operator's computer, Bash, Python) agree.
2. **Form of the key.** The script for llama.cpp and vLLM accepts every usable key instead of only generated ones. The
   class roster and the internal key keep their rules. The wrong keys that `verify` sends always differ from the valid one.
3. **What the engine reads.** llama.cpp and Basalt read a copy with the trimmed value, `secrets/engine-api-key.txt`,
   mode 600, written at every start of the engine and removed by `stop`. An engine is not started if the copy cannot be
   written. vLLM needs none.
4. **Until T-0020.** `deploy`, `switch` and `restart` check the key file before a download and before they change a
   service. A file that is unusable but not empty, or cannot be read, makes them exit 1 with nothing changed. A missing or
   empty file is treated as in v0.1.0; when Basalt has saved settings and creates a key, it says that keys handed out
   earlier are no longer valid and names `risu key`.
5. **Lines with a value.** Both scripts print such a line through one function: one line, without control characters and
   escape sequences, without keys, then shortened. The CLI removes category Cf from all remote text, which is more than
   AC-50 asks.
6. **Commands in messages.** `deploy`, `switch` and `restart` name `risu key` with the host options, and `--engine` if it was
   given. The hint to `risu restart` has the same form.

Behaviour change for the release note: a key written by hand for Basalt that contains other characters than those of
decision 1 (a dot, for example) worked in v0.1.0 and is refused by `restart` now.

Limits of hiding keys in messages:

- Hidden are the present API Key, the internal key, and every key of the form RISU generates. An earlier key that was
  written by hand cannot be known.
- Keys shorter than 16 characters are hidden only where they stand as a whole word.

Known gaps:

- The output of `caddy validate` goes through the same function as the log excerpts; no test makes the real Caddy refuse
  a configuration (D4).
- Output of third-party installers and tools is cleaned of control characters but not tested for keys; they are not given
  one.
- Nginx and the class roster cannot be reached through the CLI.
- How the real engines read the file is taken from their pinned sources; no real engine was run.

### 2026-12-23 — implementation done, coverage report

`uv run pytest -n 2 --cov=risu --cov-report=term-missing` on the tree of the commit that adds this section: exit
status 0, 226 passed in 10 min 4 s. This is not the final gate, which runs without `-n`.

| Seam | Tests | Measured coverage | Acceptance criterion | Uncovered, and why |
|---|---|---|---|---|
| Function that cleans remote text (row 1) | `test_terminal.py`, 116 | `terminal.py` 100% | AC-50 | — |
| CLI against a container and against an SSH server in the test process (rows 2, 3) | `test_remote_text.py`, 10; `test_parse.py` | `preflight.py` 100%, `transport.py` 98%, `cli.py` 92% | AC-50 | `cli.py` 158 and 209 (a script asks the terminal), 173 (a check is missing from the report), 303 (local SSH settings unusable, text of the Operator's own computer), 318-319 (Ctrl+C outside `tunnel`), 49-50 and 324 (not installed, run as a module); `transport.py` 113 and 178 (local settings; connection lost without an exit status) |
| `risu key` (row 4) | `test_key.py`, first part | `deploy.py` 82%; `read_key` completely | AC-43, AC-45 (`risu key`), D5 | — |
| First `deploy` (row 5) | `test_deployment.py`, 3; `tunnel` in `test_basalt.py` | Python as above; the remote scripts are not measured | AC-42 | `prepare` (`cli.py` 223-228, `deploy.py` 226-238): no test runs it; T-0006 brings its tests |
| v0.1.0 Deployment (row 6) | `test_v010.py`, 3 of 7 | as above | AC-42, "a healthy v0.1.0 Deployment keeps working" | — |
| Logs and replies (row 7) | `test_key.py`, 3 | remote script, not measured | AC-42, AC-50 | Output of `caddy validate`; hiding a key in the Caddy excerpt, because the real Caddy wrote none to its log |
| Same trimmed value, unusable file (row 8) | `test_key.py`, 8 | remote scripts, not measured | D5, AC-42, AC-43 | A missing or empty key file with llama.cpp and vLLM, whose behaviour this ticket does not change |
| Options of `deploy` and `switch` (not part of this ticket) | — | `deploy.py` 42, 70, 72, 78, 85, 92, 94, 99, 101, 103, 149 | — | As in T-0001; later tickets that use the options cover them |

One test was added after the approval, decided by the master on 2026-12-23: with environment variables on the Remote
Host that have the names of the script's own variables, no service process and no program the Basalt script starts has
the key in its environment. The same holds when the host turns on Bash's automatic export; that was checked once on
Bash 4.4, 5.0 and 5.2.

One-off checks: the Caddyfile written for a generated key is byte-identical to the one the version before wrote (1355
bytes, same SHA-256). The Bash functions that read the key file and hide keys behave the same on Bash 4.4.20, 5.0.17
and 5.2.21. Tests that passed from the start were shown to fail when the line they guard was taken out: two output
streams cleaned apart, the copy removed by `stop`, a leftover link at the copy's temporary path, the trimmed value in
llama.cpp and vLLM, the interrupted transfer of a large file.

Notes for later tickets:

- The three implementations of "usable" agree up to 64 KiB. A longer key is unusable for `risu key`, while the two
  scripts have no limit of their own.
- Of an unusable file, the first 100 lines are hidden in messages.
- A key shorter than 16 characters that equals a word of a message hides that word too.
- In the class-roster variant of the third-party script, which the CLI cannot reach, the engine still reads the key file
  itself.
