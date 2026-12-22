---
id: T-0000
title: Walking skeleton — risu preflight <host>
epic: 0000-walking-skeleton
status: done
blocked_by: []
---

## Context

Round 0 of the delivery model ([ADR-0001](../../docs/adr/0001-walking-skeleton-then-epic-loop.md)).
The repository has no product code, so no seam exists for a spec to be written against. This ticket
builds the thinnest path that runs end to end so that later epics have real seams to prefer. It
carries no spec and no adversarial review; that exemption ends when this branch merges to `main`.

## Deliverable

An Operator runs `risu preflight <host>` on their own computer. RISU opens the SSH Transport to the
Remote Host, runs the Preflight script shipped inside the package, parses what it prints, shows a
report in the terminal and sets the exit status. Nothing on the Remote Host is changed.

The path crosses five seams, each the worst acceptable version of itself and each really connected:

1. **CLI** — the `risu` command, its arguments, its output and its exit status.
2. **Core** — the Preflight operation, independent of any interface.
3. **Transport** — running a script on a Remote Host and returning stdout, stderr and exit status.
4. **Remote script** — the Bash that runs on the Remote Host and prints a fixed line protocol
   ([ADR-0007](../../docs/adr/0007-bundled-remote-scripts.md)).
5. **Result parsing** — turning that protocol into a Preflight report.

## Acceptance criteria

- AC1: Against a Remote Host that meets every condition, the command prints each check as passed and
  exits 0.
- AC2: Against a Remote Host that lacks a condition, the command names the failed check and exits 1.
- AC3: When the Remote Host cannot be reached, refuses the credentials, or presents an unknown host
  key, the command explains which on stderr and exits 2.
- AC4: The Preflight leaves no file on the Remote Host.
- AC5: Verification is against the real `risu` executable and a real SSH server, not a stand-in for
  either.

## 給使用者（zh-TW）

這張票做出最薄的一條完整路徑：在自己的電腦執行 `risu preflight <host>`，RISU 經 SSH 連到遠端主機，
執行隨套件發行的前置檢查腳本，把結果整理成報告印在終端機，並以 exit code 表示結果（0 通過、1 有條件
不符、2 連不上或認證失敗）。整個過程不改動遠端主機。

做完之後專案會有五個真實的 seam（CLI、核心、Transport、遠端腳本、結果解析），後續 epic 的 spec
就以它們為基礎。這張票的程式碼大部分預期會被後續 epic 取代。

## Comments

### 2026-12-22 — scope widened to v0.1.0 on the user's order

The user asked in conversation for a usable CLI by 14:00 the same day and explicitly agreed to skip
the spec, adversarial review and test-plan-table gates for it. This ticket therefore landed more than
the skeleton: `preflight`, `prepare`, `deploy`, `switch`, `status`, `verify`, `restart`, `stop`, `key`
and `tunnel`, for llama.cpp, vLLM and Basalt, x86_64 only, each behind a Caddy Gateway.

Evidence:

- Automated: `uv run pytest` → 36 passed (real sshd containers, real Caddy and uv; Basalt,
  llama-server and nvidia-smi are stand-ins).
- Real host (rented GPUtw pod, Ubuntu 22.04, RTX 5090, real CLI over SSH): Basalt and llama.cpp were
  each deployed, verified on the host, called through `risu tunnel` from the Operator's computer
  (401 without a key, a chat reply with it) and stopped. `risu prepare` installed llama.cpp in about
  a minute. vLLM was not verified on a real host before this commit.
- Not covered by automated tests: `prepare_llama_prebuilt.sh`, `prepare_vllm.sh`, and the private-glibc
  branch of `deploy_basalt.sh`.

Gates skipped and still owed: the coverage report table, `/code-review` and the security review as
pipeline stages (two independent read-only reviews were run and their findings applied), and the
harness ADR. The next epic starts from a spec.

### 2026-12-22 — vLLM verified on a real host; two fixes after release

On the same kind of pod, `risu prepare --engine vllm` installed vLLM 0.24.0 (about 7 minutes) and
`risu switch --engine vllm` deployed the team's Gemma FP8 model; `verify` passed and a chat request
through `risu tunnel` returned a reply. vLLM first exited at start-up because flashinfer's sampler
compiles with `nvcc`, which a runtime-only CUDA image lacks. The run succeeded after
`VLLM_USE_FLASHINFER_SAMPLER=0` was added by hand on the pod; `prepare_vllm.sh` now writes that
line itself, and that corrected script has not yet been run from scratch on a clean host.
The README's advice on changing engines was wrong for llama.cpp ↔ vLLM (it must be `switch`) and
is corrected.
