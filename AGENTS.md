# Agent instructions

Shared project instructions for the coding assistants Claude Code and Codex. Use the
shared contract and active-runtime section of [docs/agents/runtime.md](docs/agents/runtime.md)
when invoking skills, delegating, or configuring tools; use its handoff section when
writing or resuming from a handoff. Reuse context already read unless it changed. Each runtime owns its project
skills: Claude Code `.claude/skills/`, Codex `.agents/skills/`. Same-named skills may differ,
tuned to each vendor's prompting guidance; resolve helpers relative to the loaded skill.
Claude Code imports this file through `CLAUDE.md`; keep project rules here.

Skill names below use Claude's `/name` notation. In Codex explicitly use `$name`
or select it in `/skills`; an upstream instruction to call the Skill tool means
load and follow the named project SKILL.md using the active host's supported mechanism.

## Template maintenance

When the user asks to inspect or improve this template, keep the project tokens and
Charter placeholder intact and perform that maintenance. The product gates below
apply when adopting the template for a product; they do not force template maintainers
to invent a product or initialize the source template. Existing user authorization
and approved choices carry forward; ask only for a decision not already settled.
While `.tmpl.docs/` exists, read its README for template maintenance and save template
plans, research and change history there. Keep adopted project rules in `docs/`.

## Project Charter

**RISU - Remote Inference Serving Utility** — 透過網路（預設 SSH）在遠端機器上開啟與設定 inference service 的 Python 工具，提供 CLI、TUI 與 GUI。

Confirmed by the user on 2026-12-22 through `/grill-with-docs` and amended the same day. Domain
terms are defined in [GLOSSARY.md](GLOSSARY.md); use them as written.

**What it is for.** An Operator runs RISU on their own computer. RISU reaches one Remote Host over a
Transport (SSH by default) and creates and operates one Deployment there: an Inference Engine serving
one model, behind a Gateway, with a Key Roster. It automates the flow that the reference site
<https://llm-classroom-lab.cxphoenix.chatgpt.site/> leaves to a person pasting scripts into a server
shell. A Remote Host is any server the Operator can reach; a rented GPUtw machine is one
specialization, not the definition.

**Who it serves.** First, a teacher preparing one shared model API for a class, with one API Key per
Key Holder. A person deploying for themselves is the same flow with a roster of one. Managing many
Remote Hosts in one batch is out of scope.

**What it must do.**

- Five groups of operations: Preflight; prepare (install an Inference Engine on a Remote Host that
  lacks one); deploy and switch model; status, Verify, restart and stop; Key Roster management (show
  one key, rotate, add holders).
- Remote Hosts: Linux x86_64 with an NVIDIA GPU, and Linux ARM64 with an NVIDIA GPU (GB10 machines
  first). Only x86_64 works so far. Inference Engines: llama.cpp, vLLM and Basalt; which of them a
  GB10 machine gets is still open. Gateway: Caddy.
- Operator computers: Windows (first priority), macOS and Linux.
- The CLI is the product and the only interface guaranteed complete; every feature lands there first.
  The TUI comes second and the GUI last; both are conveniences that wrap the common path
  (Preflight, deploy, status, handing out keys) and send the Operator to the CLI for the rest.
- Messages in Taiwan Traditional Chinese by default, switchable to English and Japanese. Command and
  option names stay English.
- Every operation that changes a Remote Host is safe to run again: existing model files and the Key
  Roster are kept, and a rerun after a failure continues rather than starting over.
- Distributed under MIT on PyPI, runnable with `uv tool install` or `uvx`.

**Constraints.**

- Agentless: RISU leaves no resident program on the Remote Host, and the Remote Host's own files are
  the truth about its Deployment ([ADR-0006](docs/adr/0006-agentless-remote-execution.md)).
- The scripts run on the Remote Host ship inside the RISU package at a pinned version
  ([ADR-0007](docs/adr/0007-bundled-remote-scripts.md)).
- SSH is implemented with a Python library, not the system `ssh` executable, and sits behind a
  replaceable Transport.
- Secrets do not settle on the Operator's computer: SSH passwords are never stored, a Hugging Face
  token is passed for one run only, and API Keys stay on the Remote Host unless the Operator
  explicitly exports them.
- One Deployment per Remote Host. A Profile holds only non-secret content, and the Remote Host wins
  when the two disagree.
- RISU needs a root Bash on the Remote Host.

**Not RISU's job.** Installing NVIDIA drivers or a system-wide CUDA (Preflight checks and reports them);
RISU may place CUDA runtime libraries in its own directory for an Inference Engine to use. DNS, TLS
certificates and cloud port forwarding: RISU's responsibility ends at the Gateway on the Remote Host.
It accepts a public URL from the Operator and verifies against it, and offers an SSH tunnel for
verifying without a public entry.

**Deferred.** Listed with reasons and revisit conditions in
[.proj.specs/OPEN-QUESTIONS.md](.proj.specs/OPEN-QUESTIONS.md).

**Walking skeleton.** `risu preflight <host>`: read-only, crossing five seams (CLI, core, Transport,
remote script, result parsing), verified with the real CLI against a local SSH container.

**Gate (product work):** the Charter above is filled in. Until the walking skeleton merges to `main`,
the only permitted product work is that skeleton; after it, every ticket has a spec behind it.

## Delivery model

Work ships as **epics**. One epic = one spec = one pass through the pipeline = one demoable
increment. Finish an epic, then return to stage 1 for the next one.

Round 0 is the **walking skeleton**: the thinnest path that runs end to end, built so that real
**seams** exist. It carries no spec and no adversarial review, because both take seams as input and
a new repository has none yet. That exemption expires the moment the skeleton merges to `main`;
every ticket after that has a spec behind it.
See [ADR-0001](docs/adr/0001-walking-skeleton-then-epic-loop.md).

## Pipeline

| # | Stage | Skill | Gate before moving on |
|---|---|---|---|
| 1 | Converge the requirement | `/grill-with-docs` | user confirms shared understanding |
| 2 | Write the spec | `/to-spec` | spec **and** traceability matrix exist |
| 3 | Adversarial review | 4 fresh-context subagents, ≤2 rounds | all four axes validly complete; zero P0 findings |
| 4 | Break into tickets | `/to-tickets` | user approves the breakdown |
| 5 | Implement | `/implement` + `/tdd` | test plan table approved, then red → green |
| 6 | Review the change | `/code-review` | direction and requirement confirmed |
| 7 | Security review | `/security-review` | findings triaged and resolved |
| 8 | End-to-end | see workflow doc | behaviour verified against the real surface |
| 9 | Land it | PR, or `--no-ff` merge with no remote | on `main` |

Stage detail, gates, exceptions, and the epic close-out: **[docs/agents/workflow.md](docs/agents/workflow.md)**.

**[docs/agents/issue-tracker.md](docs/agents/issue-tracker.md) is the tracker configuration** —
read it before `/to-spec` or `/to-tickets` writes a file. Its paths and statuses override
upstream examples; use the existing configuration without asking to set it up again.

## Hard rules

1. **One branch per ticket:** `tickets/<ticket-id>/<ticket-slug>` (e.g. `tickets/T-0007/session-store`).
   Ticket ids are global, sequential, and permanent — branch names depend on them never changing.
2. **Two tables gate a ticket's tests.** A **test plan table** before the first test is written, which
   the user approves; a **coverage report table** when the ticket closes. Between them, `/tdd` governs
   the loop: one seam, one test, one minimal implementation per cycle.
3. **Adversarial review runs a frozen prompt in fresh contexts.** Each axis in each round uses a new
   reviewer conversation without the parent transcript. Round 2 replays round 1's prompt verbatim; only the
   spec version changes. Two rounds is the ceiling. P0 findings surviving round 2 mean the epic is
   too large: split it and restart at stage 1.
4. **Verify against the surface that actually runs the behaviour.** `/agent-browser` drives
   Chrome/Chromium and Electron over CDP, so it verifies browser-reachable surfaces only. Any other
   surface — a native client, a daemon, a CLI, a game server — needs a harness this project supplies.
   State which surface a verification covers whenever you report one.
5. **Skills own their output.** Every `git commit` invocation (including amend) must use `/tw-emoji-commit`, PR descriptions use
   `/tw-emoji-pr-note`, release notes use `/tw-emoji-release-note`. Load the project copy even if a global skill has the same name. Generate and sanitize
   the message with that skill, then use a UTF-8 message file for Git. If one is
   unavailable, stop the affected action and report; do not write a fallback message.
6. **Code is written with `/ponytail`** (level full), in every session and every role: load the project copy
   before writing, fixing or refactoring code or tests, and aim for the smallest change that fully solves the
   task. `harness-executor` cannot load skills, so the handoff carries the skill's rules. The gates of this
   file come first: the test plan, `/tdd`, the coverage table, reviews and commit rules are never cut, and
   its reply format does not replace a required report. A `shortcut:` comment names a limit, never how to
   exploit a weakness. `/ponytail-review` may supplement `/code-review`, not replace it.

## Orchestration

Work runs in three tiers. The **decider** is the main session, on the model and effort
the user chose in the host: it understands the request, plans, delegates, makes the
final call, talks to the user and commits. The **executor** applies approved changes
and runs every command whose output a gate or a verifier judges, reporting raw output
and exit status; when the decider delegates a ticket's implementation, the executor
also runs the transcribed `/tdd` loop, red and green runs included. The **verifier**
reviews, challenges and confirms from evidence. It inspects read-only (reading, listing
and searching files, `git show`/`diff`/`log`/`status`, CodeGraph queries) and leaves
checks, builds, tests, scripts and anything that changes state to the executor, whose
output comes back to it. The decider may make a trivial edit, with the quick checks
that edit needs, when delegating would cost more than the work. Roles, delegation and
the verification hand-off: [docs/agents/orchestration.md](docs/agents/orchestration.md).

**Role setup reminder.** The main session gives this reminder and the CodeGraph one;
subagents skip both. When `docs/agents/template-source.json` exists (an initialized
project) and lacks your runtime's key (`roles.claude` in Claude Code, `roles.codex` in
Codex; the other runtime's key does not matter), tell the user once per session, at the
start of your first reply, which model and effort the executor and verifier role files
currently set (read them first), and offer `/setup-roles`. Change role models only
through that skill. Role setup changes only the active runtime's role files (Claude
Code `.claude/agents/`, Codex `.codex/agents/`) and its own key; template maintenance
and skill-tree porting still edit both trees. The reminder blocks nothing.

## Code map

[CodeGraph](https://github.com/colbymchenry/codegraph) indexes the repository into a
local graph of symbols, calls and imports. When `.codegraph/` exists at the repository
root (in a git worktree, the worktree's own root), query it before grep, find or broad
file reads to locate symbols, callers, callees and impact: the `codegraph_explore` MCP
tool, or `DO_NOT_TRACK=1 codegraph explore "<question>"` in a shell. Otherwise skip
CodeGraph. Read a file directly before editing it or citing it as evidence; the index
can lag behind recent edits.

**CodeGraph reminder.** In an initialized project where your runtime's file still
registers CodeGraph (`mcpServers.codegraph` in `.mcp.json` for Claude Code,
`[mcp_servers.codegraph]` in `.codex/config.toml` for Codex) and `.codegraph/` is
absent, mention the setup once per session at the start of your first reply, in the
same message as the role setup reminder when both apply. Installing the CLI and
indexing are the user's call; removing the registration declines it. Registration,
install, indexing and privacy: [docs/agents/codegraph.md](docs/agents/codegraph.md).

## Language

All Chinese output uses Taiwan Traditional Chinese, including conversation, documents,
comments and Git messages. Keep customary English technical terms (commit, PR, API,
cache, log, debug). Correct inconsistent source wording before presenting it.
Document language and bilingual sync rules: [docs/agents/language.md](docs/agents/language.md).

## Repository layout

```
.proj.specs/
  OPEN-QUESTIONS.md               deferred architecture-level decisions
  NNNN-<epic-slug>/
    spec.en.md                    source of truth
    spec.zh-TW.md                 audit translation for the user
    traceability.md               {type x field x boundary} -> acceptance criteria
    review/prompt.md              the frozen adversarial-review prompt
    review/round-N.md             findings, graded P0 / P1 / P2
    reports/*.html                standalone evidence reports
  _reports/*.html                 project-level reports
.proj.handoffs/                   session handoffs; local only, gitignored
.proj.sessions/                   master/sub session state and review files; local only, gitignored
.proj.tickets/
  NNNN-<epic-slug>/
    T-NNNN-<slug>.md              status lives in frontmatter, not in the path
docs/adr/                         architecture decisions
docs/agents/                      the docs this file points at
```

Both `.proj.specs/` and `.proj.tickets/` are committed: they are the evidence chain behind every
review and every deferral. `.proj.handoffs/` is not: a handoff expires, so it stays out of history.

## Build and test commands

Portable structure check: `python3 scripts/verify-project.py` (Python 3.11+).
Only while `tests/test_init_project.py` exists, also run
`python3 -m unittest discover -s tests -v` for template maintenance. Initialization
removes that template-only test; a product establishes its own test commands.
These checks verify template plumbing, not product behavior.

Product: `uv sync`, then `uv run pytest` (needs Docker running; the tests start throw-away sshd
containers and fail, not skip, without it). Coverage: `uv run pytest --cov=risu
--cov-report=term-missing`. The CLI is `uv run risu`.
During a ticket run only the affected tests. The one full run is the final gate:
`uv run pytest -n 4 --cov=risu --cov-report=term-missing`. Without `-n` the suite runs once after the last ticket of a
batch and once before a release. How to use the stand-ins, the container fixture and the v0.1.0 fixtures:
[tests/README.md](tests/README.md).

## Reference

- **[docs/agents/workflow.md](docs/agents/workflow.md)** — the nine stages in full: entry conditions, gates, the walking-skeleton exemption, epic close-out, branching and landing.
- **[docs/agents/issue-tracker.md](docs/agents/issue-tracker.md)** — where specs and tickets live, ticket frontmatter, the six status views, how blocking is derived.
- **[docs/agents/orchestration.md](docs/agents/orchestration.md)** — the three tiers, role files per runtime, `/setup-roles`, and the verification hand-off.
- **[docs/agents/session-coordination.md](docs/agents/session-coordination.md)** — Claude Code desktop only: one master session and one sub session per ticket; who approves, how sub sessions report, the global review and the review committee, merging and changing the master. A session started as a master or a sub session reads it first.
- **[docs/agents/codegraph.md](docs/agents/codegraph.md)** — CodeGraph registration, install, indexing and privacy.
- **[docs/agents/review.md](docs/agents/review.md)** — the four adversarial-review axes, P0/P1/P2 grading, and the two-stage security review.
- **[docs/agents/language.md](docs/agents/language.md)** — which documents are English, which are Traditional Chinese, and how the bilingual spec stays in sync.
- **[docs/agents/domain.md](docs/agents/domain.md)** — how to consume `GLOSSARY.md` and ADRs while exploring.
