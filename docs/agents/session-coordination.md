# Session coordination: one master, several sub sessions

**Claude Code desktop only.** Codex sessions ignore this file. It describes how work on this
repository is split across Claude Code desktop sessions. It sits above the three tiers in
[orchestration.md](orchestration.md): every session described here is a main session (a decider),
and inside a sub session the decider / executor / verifier method runs as before. What it adds is
which main session does what. Decision record:
[ADR-0008](../adr/0008-master-and-sub-sessions.md).

Words used here:

- **Master**: the session that holds the global picture. It runs pipeline stages 1 to 4 and the epic
  close-out with the user, schedules, runs the global review, allocates shared things and merges.
  It does not implement a ticket and runs no test in a sub session's worktree.
- **Sub session**: one session for one ticket, from stage 5 on, in its own worktree. It has its own
  judgement about that ticket and sees only that ticket's context. It is **active** until it is
  archived, whatever it is doing or waiting for.
- **Lead master**: the one master that manages numbering, shared files and the merge order. With a
  single master, that master is the lead (section 11).
- **Global review**: the master's check of a sub session's request, authorization need or result
  against everything the sub session cannot see. It is not the stage 3 adversarial review, which
  keeps its own rules in [review.md](review.md).
- **Routine report**: progress inside an approved plan that asks for nothing. Everything else,
  including a stage result, is non-routine.
- **Address** (in "no secrets, addresses or personal data"): the IP address, host name or internal
  URL of a real machine or service that is not public, or a user name inside a local path. Loopback
  (`127.0.0.1`, `::1`, `localhost`), documentation names and ranges (`example.com`, `192.0.2.0/24`),
  throw-away test containers and public documentation URLs are not addresses. In pasted output,
  replace a real address with `<redacted>` and a user name in a path with `<user>`, and say that
  you did; that is the only edit allowed to raw evidence.
- **Codex**: OpenAI's `codex` command-line agent, used here only as a read-only reviewer.
  **agy**: Google's Antigravity command-line agent, used here only as a committee member.
  **ultracode**: a mode the user switches on in the master session; no rule here depends on it.

Messages between sessions are written in Taiwan Traditional Chinese, so that the user can follow
them. The fixed phrases this file quotes in English ("begin", "released for <SHA>", "switched to
<title>" and so on) stay as written. Ticket Comments are in English.

Tool behaviour stated below was read from the app's tool descriptions on 2026-12-22. Section 12
lists what has not been tried live.

## 1. Settings

| Session | Model | Effort | Notes |
|---|---|---|---|
| Master | `claude-fable-5-2` | medium | ultracode on; the user sets these in the app |
| Sub session | `claude-opus-5-6` | high | started at the master's effort, then raised (section 3) |

- A sub session starts in its master's permission mode. Between sessions in different modes the app
  holds a message for the user's approval, and a held message can lapse without the sender being
  told. If the user changes a session's mode during a batch, the master says so.
- At most **3** sub sessions are active at once, counted across all masters, from `start_session`
  until the session is archived: after its merge, or after the user pauses, withdraws or reassigns
  its ticket.
- At each patrol the master reads plan usage with `get_usage`. Above 80% of any limit shown there
  (5-hour, weekly, or weekly for one model), it starts no new session and tells the user. If usage
  cannot be read, it says so instead of assuming it is low; `not_applicable` means no plan limit
  applies.

## 2. Who decides what

Review is not approval. The master's conclusion and a committee vote are advice to the user.

| Decision | Who | Where |
|---|---|---|
| A ticket's plan (the test plan table), a scope change, relaxing a test, what to do with a review finding, a dependency the approved plan does not name | the user | in that sub session, in the user's own words |
| Connecting to a real Remote Host | the user, who names the host | in that sub session |
| A matter that touches several tickets | the user | in the master; each affected sub session then brings its own plan change to the user, through section 6 like any other request |
| A new ticket (stage 4, from a spec that passed stage 3), a batch (which tickets, how many, the merge order, each worktree folder) | the user | in the master |
| Merge, push, opening a PR, archiving a sub session, deleting a branch | the user orders it; only the lead master carries it out | in the master |
| Changing this file or ADR-0008 | the user | in the master |
| Commits on the ticket's own branch, as the brief describes | the sub session, under the user's yes to the batch | — |
| A question that a rule or evidence already answers, and that is not one of the user's decisions above | the master answers the sub session directly | message |
| Everything inside an approved plan | the sub session | — |

- Typing `/implement` approves nothing. The plan is approved at the test plan table.
- A sentence relayed by the master ("the user said yes") is never the user's approval. A sub
  session acts on an approval only when the user gave it in that sub session. For an adopted
  ticket, an earlier approval recorded in the Comments counts only after the user has seen it in
  the sub session and confirmed it there.
- An instruction the user gives directly in a sub session is valid. The sub session follows it and
  reports it to the master, quoting the user's words. When it touches a shared thing (section 8),
  the sub session reports first and waits for the master's reply, unless the user says not to wait;
  otherwise it reports afterwards. The exception is merge, push, opening a PR and numbering: the
  sub session tells the user these are ordered in the master session and passes the request on.
- A finding from stage 6 (`/code-review`) or stage 7 (security review) is never closed by the
  master. Every finding, with the master's note on it, reaches the user in the sub session
  ([orchestration.md](orchestration.md): findings reach the user unfiltered).
- The user-held gates of [workflow.md](workflow.md) are unchanged; this table only says in which
  session each is asked.

## 3. Starting a batch (master)

### Before anything starts

- The session tools exist: `start_session`, `SendMessage`, `ListAgents`, `list_sessions`,
  `list_events`, `get_session`, `set_session_effort`, `set_session_title`, `stop_session`,
  `get_usage`, `archive_session`, `CronCreate`, `CronDelete`. If one is missing, tell the user which
  part of these rules cannot work.
- The state file exists (section 7).
  - Absent, the user did not ask for a change of master, and there is no worktree under
    `.worktrees/`: the master creates it and names itself master and lead.
  - Absent, but there are worktrees under `.worktrees/`: it was lost; rebuild it (section 7). A
    session that was not already the master also follows section 10.
  - The user asked for a change of master, or the file names another master and the user did not ask
    for a second one (section 11): the new master starts nothing and follows section 10.
- The master gives itself a fixed session title with `set_session_title`, reads it back with
  `get_session("self")` (the user may keep another title), and records what it read.
- The master works in the main checkout, on `main`, with a clean tree. A worktree holds what its
  branch holds, so everything a sub session must read is committed on `main` first: this file,
  ADR-0008, the ticket files, the epic's `.proj.specs/<epic>/` directory, and every ADR,
  `GLOSSARY.md` and `OPEN-QUESTIONS.md` change from stages 1 to 4. The master commits these on
  `main` when the user says so, never on a ticket branch (the Comments entry of an adopted ticket
  is the one exception).
- If the main checkout is not on `main` or is not clean, the master starts nothing. It shows the
  user `git status --short --branch` and asks what to do.
- `git fetch`, then compare `main` with `origin/main`. Behind: `git merge --ff-only origin/main`.
  Ahead: ask the user whether to push, each time; an earlier yes does not carry over. Diverged: ask
  the user.

### The batch

1. Candidates are the Frontier view of [issue-tracker.md](issue-tracker.md), plus every In flight
   ticket (`processing` or `review`) that no live session owns. A ticket that is `done` or
   `pending` on `main` is so. Otherwise read its status from its branch when one exists
   (`git branch --all --list "*tickets/<id>/*"`, then `git show <branch>:<path>`): `main` still says
   `todo` until the merge. Skip a ticket whose state-file row names a live session. Read the full text of each candidate.
   - A ticket is a candidate only if its epic has a spec that passed stage 3 (the Charter gate in
     `AGENTS.md`).
   - **No candidate means no batch.** Tell the user so, name what is paused, and offer the next
     epic from stage 1 in this session. `/grill-with-docs`, `/to-spec` and `/to-tickets` are
     user-invoked: ask the user to type each one when its stage comes. Return here after stage 4.
2. Estimate which files each will touch, where they overlap, and how long each will hold a shared
   resource (section 8). Check the shared test image rule there.
3. Run the fixed second review (section 6, step 4) on the proposal. Then propose to the user: which
   tickets, how many at once, the merge order, and the worktree folder of each
   (`<repo>/.worktrees/<ticket-id>`). Say that a yes allows the master to start sessions in those
   folders at high effort, each sub session to commit on its own ticket branch, and the master to
   commit the Comments entry of an adopted ticket there. Wait for it.
4. For each approved ticket:
   - `git fetch`, then create the worktree with the branch name hard rule 1 requires:
     `git worktree add .worktrees/<ticket-id> -b tickets/<ticket-id>/<slug> main`.
     `.worktrees/` is gitignored. Do not use the app's automatic worktree: the app adds its own
     prefix and suffix to the branch name.
   - Start the session with `start_session`: `initiation: "user_asked"`, `context: "fresh"`,
     `title`, `name: "t-<nnnn>"`, `cwd` the worktree's absolute path, `use_worktree: false`,
     `model: "claude-opus-5-6"`, the master's permission mode, `wake_when_done: true`, `background`
     (the BACKGROUND lines of the brief; the tool requires at least 80 characters) and `prompt` (the
     brief, section 4). The sub session reads the rules, ends its turn and waits.
   - In the same turn check it with `get_session`: a session in a folder the app has never opened
     may wait for the user to trust the folder, and does not wake the master if it fails. If it
     waits, tell the user to open it. If its model is not `claude-opus-5-6`, ask the user to set it.
   - Call `set_session_effort` for high. The app may ask the user; take the resulting level from the
     tool result. If the change is refused, unanswered or lowered, tell the user and do not go on
     until the user says which effort to run at.
   - Send the sub session its first message, to the session id that `start_session` returned:
     "begin", with the effort level. Every later report is a reply to this message's address.
   - Record the session in the state file as "starting". It becomes "running" when its first report
     arrives.

**Adopting a ticket already in flight**, including one whose sub session failed. When the branch
exists, add the worktree without `-b`: `git worktree add .worktrees/<ticket-id>
tickets/<ticket-id>/<slug>`, after the main checkout has left that branch. When the worktree exists
too, use it as it is. In this order:

- Uncommitted work that belongs to the ticket is committed on its branch, as work in progress, on
  the user's order, before the main checkout leaves that branch.
- A failed session is archived, on the user's order, once its work is committed and nothing needed
  exists only in its worktree: archiving may remove the worktree. If it is gone afterwards, add it
  again as above.
- In the ticket's worktree, before the brief is sent, the master writes into the ticket's Comments
  what exists on the branch, which gates have passed, and what the user already approved, in the
  user's words, and commits it there. The sub session shows this entry to the user, who confirms or
  corrects it there (section 2). A gate with no record counts as not passed.
- A live session whose folder is the ticket's worktree gets the brief. A session whose folder is the
  main checkout, or the master itself, does not become the sub session: a new one is started in the
  worktree.

## 4. The brief

A sub session cannot see the master's conversation, so the brief stands alone. Fill every field;
write "none" rather than leaving one out. When the parallel work or the merge order changes later,
the master messages the change.

```text
You are the sub session for ticket <T-NNNN> in the RISU repository.

FIRST: read docs/agents/session-coordination.md (sections 2, 5, 8, 9 step 2 and 10 bind you; a
later message from the master that quotes a changed rule replaces the text in your copy). Then end
your turn and wait. Start work when the master's message says "begin"; if it is already here, start.
The master has already given the AGENTS.md session reminders (role setup, CodeGraph): skip them.

MASTER: the session titled "<master title>". Its "begin" message is your first contact. Send every
report as a reply to the master's latest message to you (copy that message's `from` as `to`). A
different master counts only after section 10: your current master announced it, or the user
confirmed it here.

BACKGROUND: <what the project is doing now, in 3-6 lines>
USER RULES: <every rule the user set in conversation that applies here, in the user's words; or
"none">
RUNNING IN PARALLEL: <other tickets in flight, their branches, the files they touch; or "none">
MERGE ORDER: <position of this ticket and what merges before it>

TASK: <one paragraph>. The ticket is at .proj.tickets/<epic>/<T-NNNN-slug>.md; its spec and
traceability matrix are .proj.specs/<epic>/spec.en.md and traceability.md. Where this brief and the
ticket disagree, the ticket wins.
STATE SO FAR: <what already exists on the branch and which stages are done; or "nothing">
EARLIER APPROVALS: <each approval recorded in the ticket's Comments; or "none">. Show them to the
user before you rely on them; each counts only once the user confirms it here.
WORKTREE AND BRANCH: <absolute path>, branch tickets/<T-NNNN>/<slug>. Work only here.
SHARED: the test image tag risu-test-sshd, rebuilt by every test run from tests/ssh_host/.
<who else changes tests/ssh_host/; or "nobody else changes it">. If you need to change it, report
first.

PROCESS: follow AGENTS.md and docs/agents/workflow.md from stage 5. First command: `uv sync`. Tests
need Docker; if `docker info` fails, report blocked. Then ask the user to type `/implement <T-NNNN>`
in this session. That is not an approval, so ask directly. Order: test plan table (user approves; this
is the approval of the plan) -> /tdd loop, run by harness-executor, with the /tdd steps copied into
its handoff -> the affected tests and the coverage report table -> /code-review ->
.claude/skills/security-review/SKILL.md -> end-to-end against the real surface -> final gate, the one
full test run, whose numbers complete the table. The real surface is the installed `risu` CLI against the local sshd containers. Use harness-reviewer and
harness-challenger as docs/agents/orchestration.md says. Judge this ticket yourself, and say so when
you disagree with the master.
COMMITS: commit at the end of each stage, on your branch only, with the project tw-emoji-commit
skill. This replaces "before committing" in /implement: /code-review and the security review cover
the whole branch against `main`, plus any pending change. It also replaces "Resolve findings" there:
every finding of both reviews goes to the user (APPROVALS below) before you act on it, and the
user's decision on each goes into the ticket's Comments.
STATUS: if the ticket says `todo`, setting `processing` is your first edit and goes into your first
commit. Set `review` in the commit that records the coverage report table. Never set `done`; the
lead master does that after the merge.

REPORT to the master when a stage completes, when you need a decision, when you are blocked, before
you hold a shared resource for long, and when you end a turn in which you did new work. Conclusion
first in one sentence; then commit SHA, raw evidence (command, exit status, output), the decision
needed and your recommendation; keep measured apart from inferred. Decisions, blocks, stage results
and the final gate also go into the ticket's Comments and are committed. Routine progress is one
message line, not a commit. Comments are in English; messages and what you say to the user are
Taiwan Traditional Chinese.
APPROVALS: before you ask the user for a decision or an approval, send the question and evidence to
the master and end your turn; ask the user after the master replies, and show the master's notes.
Right after you ask the user anything, send the master one line: "asked the user: <what>".
WAITING: whenever you end a turn waiting for the master (a question, or the final-gate release),
tell the user here in one line what you wait for and since when, and create a one-shot CronCreate
job (`recurring: false`) 30 minutes ahead. "received, reviewing" is not an answer: when it arrives,
delete the job and create a new one 30 minutes ahead. Delete the job for good only when the answer
or the release arrives. If it fires first, tell the user in one line that the master is not
answering, and stay stopped.
FINAL GATE: if main has moved, first bring it in with `git merge --no-commit main` (never rebase)
and commit with the commit skill. If that merge or a later fix changed product code after
/code-review, repeat stages 6 to 8 for that change (/code-review, the security review and the
end-to-end check). Then report the full HEAD SHA and wait for "released for <SHA>". Run the gate only when that SHA equals your HEAD.
NOT YOURS: merge, push, opening a PR; new ticket, ADR or epic numbers (ask the master); edits to
AGENTS.md, GLOSSARY.md, docs/adr/, docs/agents/, .proj.specs/OPEN-QUESTIONS.md or the epic's spec,
traceability and review files (your own review/security-<T-NNNN>.md report is yours) beyond what
the ticket, this brief or a later clearance from the master names: <allowed edits, or "none">.
OFF LIMITS: connect to no real Remote Host, by SSH or by any tool that manages one, unless the user
names it and says yes in this session. Secrets, addresses and personal data never go into a file, a
commit or a report (loopback and documentation addresses are allowed; in pasted output replace a
user name in a path with <user> and say so). Stop only programs you started. <ticket-specific items
or "none">

DONE WHEN: <acceptance criteria ids> are met; under one release, on one clean committed tree that
contains current main, `uv run pytest -n 4 --cov=risu --cov-report=term-missing` passed; the command, its
exit status and output, the gated SHA and the coverage report table updated with these numbers are in
the ticket's Comments; the last Comments line reads "READY TO MERGE at <gated SHA>"; you have
reported and ended your turn. The master merges. If the master tells you the evidence must be rerun,
that line is void until the gate has been rerun and reported.
```

## 5. Reporting (sub session)

Report to the responsible master as the brief says. Three rules about waiting:

- **Before asking the user for a decision or an approval**, send the question and evidence to the
  master and end the turn. Ask the user after the master's reply, and include the notes the master
  sent. After the user answers, report the answer to the master in the user's words. These go
  straight to the user without the master: the request to type `/implement`, the request to confirm
  approvals the master recorded for an adopted ticket (section 2), one-line notices (what
  you wait for, the master not answering), a change of master (section 10), and telling the user
  that a merge or push is ordered in the master session. A stage that needs no approval continues
  without waiting.
- **Before the final gate**, report and end the turn, and start only after the master's release. The
  gate uses the shared test image, and the master merges only when nothing but the ticket file has
  changed after its SHA. A message reaches a working
  session only between its tool calls, possibly too late to prevent the run. `stop_session` is the
  master's emergency stop, not a substitute for the release.
- **While waiting**, the WAITING rule of the brief applies: one line to the user, and a one-shot
  `CronCreate` job 30 minutes ahead, replaced by a new one 30 minutes ahead when the master answers
  only "received, reviewing". An idle session has no clock; without the job the notice would never
  be sent.

To keep two sessions from waking each other forever: a turn that only received a message needing no
action ends without a report, and the master does not answer routine reports. The app may still
continue the master when such a turn ends; with no new report and no change of state, the master ends
that turn without sending anything.

Silence is not agreement. Without a reply the sub session stays stopped and does not proceed on a
guess. It does not ask the user to decide the pending question in the master's place; the user may
of course choose to (section 2).

## 6. Global review (master)

The sub session sees local context only. Keeping its work consistent with the global context (other
work in flight, decisions already approved, the merge order, shared files) is the master's most
important duty.

A line that says a sub session is waiting for the user ("asked the user: …") is relayed to the user
in the master session at once, with the session's title.

For each non-routine report the master first sends one line, "received, reviewing". Then, in order:

1. **Verify.** Read the diff, the log and the files yourself at the reported commit
   (`git diff main...<SHA>`, `git show <SHA>:<path>`); read the worktree itself only while its
   session is stopped. A report is a claim, not evidence.
2. **Try to refute**, unless step 1 found a rule that answers the question in its own words, or the
   report is a final-gate release request (section 8 lists its checks). Write the question, the
   diff and the evidence to files under `.proj.sessions/reviews/<YYYYMMDD-HHMM>-<ticket>/` and give
   their paths to an independent `harness-challenger` (fresh context; it reads files and has no git
   tools). Ask: does the problem really exist; does it really need the user; what does each possible
   answer do to the other tickets, approved decisions and the merge order.
3. **Sort.**
   - The report asks for nothing, and steps 1 and 2 found nothing wrong → note it in the state file
     and answer "noted". Done.
   - Steps 1 or 2 found something wrong → tell the sub session what to correct. Done.
   - A rule or evidence answers it, and it is neither a stage 6 or 7 finding nor another decision
     that section 2 gives to the user → reply to the sub session with the answer and the quoted
     source. Done.
   - Otherwise it goes to the user → next step.
4. **Fixed second review** by Codex. It runs before a sub session is cleared to ask the user for a
   decision or an approval, and before three of the master's own requests: a batch proposal, a
   ticket breakdown (stage 4) and a merge. Interview questions in stage 1, commits and pushes of
   `main` do not need it. If the matter is already known to touch more than one ticket or to be hard
   to reverse, skip this step and convene the committee (below); Codex's committee vote is then the
   fixed second review. The master's own three requests are not committee matters by themselves.
   Write a prompt file that states the question, names the files and SHAs to read, and says: open
   nothing else, in particular not `.proj.handoffs/` or `.proj.sessions/state.md`; use no MCP tool
   and no web search; change nothing; you are a read-only reviewer, not the main session, so skip
   the `AGENTS.md` session reminders. Then:

   ```bash
   cd "<repo, written D:/path not /d/path>" && codex exec -s read-only --ephemeral \
     -m gpt-6.3-astra -c model_reasoning_effort='"high"' -c web_search='"disabled"' \
     -C "<repo, same form>" -o "<output file>" - < "<prompt file>"
   ```

   Put the output file outside the repository (the session scratch directory). Copy it into the
   review folder only when the matter is closed, including any committee, so that no later reviewer
   finds it there.
   Do not add `--ignore-user-config`: with it the read-only sandbox refuses reads on this machine.
   The sandbox enforces "no writes"; the limits on MCP, web search and which files are opened are
   instructions only. Run it in the background. After a non-zero exit, an empty output file, an
   unusable answer, or no finish within 30 minutes (then stop it), try once more. If that fails too, there is "no second review": the master puts those words and the reason
   in its notes, and the user, seeing them, decides whether to go on without it.
5. **Disagreement.** If the master, the challenger and Codex do not reach the same conclusion,
   convene the committee now; this also holds for the master's own requests. Codex then answers a
   second time, blind and from the frozen prompt, and both of its answers go to the user.
6. **Reply to the sub session**: cleared to ask the user, with the master's, the challenger's and
   Codex's notes attached, disagreement included; or what to change first. The sub session asks the
   user itself. The master says in its own session which sub session now waits for the user and for
   what. At the next patrol it checks that the sub session moved; if not, a held message may be
   waiting for the user's approval in that session, or may have lapsed, and the master tells the
   user.

**What leaves the machine.** Codex and agy read the checkout themselves, so checking the prompt is
not enough. Before each run the master runs, in the main checkout **and in every worktree under
`.worktrees/`** (Git does not list a nested worktree's files from outside):

```bash
git status --short --ignored --untracked-files=all -- . ':(exclude).venv' \
  ':(exclude)**/__pycache__' ':(exclude).pytest_cache'
```

It looks for secret files: `.env` or `.env.*` other than `.env.example`, key or token files, and
local runtime settings such as `.claude/settings.local.json` and `.codex/*.local.toml`. It also
checks that the prompt, the evidence files and the named files contain no secret, address or
personal data. If anything turns up, run neither tool; tell the user which file is in the way, and
until it is settled treat the review as "no second review". A file the user has looked at and allowed
is settled while its content is unchanged; record that in the state file.
Three things are kept out by the prompt's instruction only, and the user knows it:
`.proj.handoffs/` and `.proj.sessions/state.md`; files outside the repository (Codex's sandbox
limits writes, not reads); and the author names and e-mail addresses in the Git history.

### Review committee

It never replaces or votes on the stage 3 adversarial review, where
[ADR-0003](../adr/0003-adversarial-review-fixed-axes-two-rounds.md) still forbids voting.

- Members: `harness-reviewer` (fresh context), Codex, and agy. The master chairs and does not vote.
- One frozen prompt file for all three. It holds the question, the evidence and the limits step 4
  lists for its prompt, and no earlier opinion: not the master's, not the challenger's, not an earlier Codex answer.
- Each member reviews alone. Outputs are written outside the repository (the session scratch
  directory) and moved into `.proj.sessions/reviews/<id>/` only after every member has finished or
  failed. That keeps them out of the workspace agy is confined to; for Codex and the Claude reviewer
  blindness rests on the prompt's instruction to open only the named files.
- Each returns one of **agree / agree after changes / object**, with evidence.
- A tool that fails, is not signed in, or returns nothing usable is recorded as **did not vote**,
  never as agree. Fewer than two votes cast is "no committee result", reported with the counts. When
  Codex's vote stands in for the fixed second review, try it once more first; if it still fails, the
  notes also say "no second review" (step 4).
- Codex: the command in step 4 with effort `"ultra"`.
- agy, run from the repository root (its workspace is the current directory):
  `agy -p "Use only your file-reading tool. Read <prompt file, repository path> and do what it says." --mode plan --sandbox --output-format text --print-timeout 10m < /dev/null > "<output file>"`.
  Give the path, never the prompt text itself: inside double quotes Bash would run any backticks in
  it. Do not add `--disable-slash-commands`; agy then warns that plan mode has no effect. Headless
  agy cannot run shell commands. It exits 0 even when it produced nothing. Plan mode refusing a write
  is the model following the mode, not an enforced sandbox: run `git status` after every agy run and
  report any change.
- An objection that carries evidence is checked before anything else. It is not outvoted.
- The result goes to the user as advice. If members still disagree after the check, the user gets
  every position with its evidence and decides.

## 7. Patrol (master)

State lives in `.proj.sessions/state.md`, which is gitignored and local to this machine. Header: the
lead master's title, every master's title, an incoming master if a change is under way, the rules
the user has set in conversation, the merge order, every number allocated but not yet on `main`,
open questions. One row per sub session: session name and id, ticket, worktree, branch, responsible
master, permission mode, state (starting / running / waiting for the user / waiting for the master
/ ready to merge), last report (time and one line), the approved plan in one line with the user's
words. Each master writes its own rows and its own title line; the lead writes the rest of the
header. Every master re-reads the file at the start of a turn and stops acting as master if the
file no longer names it; a master taking over by section 10 is the exception until it has written
itself in. If the file is lost, rebuild the rows from `list_sessions`, `git worktree list` and
ticket Comments, and ask the user for the rules that were only in conversation.

While a batch is active, create a patrol with `CronCreate`, about every 20 minutes (for example
`7,27,47 * * * *`). The job lives only in the running session, fires only while the session is
idle, may fire late, and expires after 30 days: create it again after a restart and delete it when
the batch ends. A batch ends when every ticket in it is merged, paused or withdrawn. A paused or
withdrawn ticket is set to `pending` on `main`, with the fields [issue-tracker.md](issue-tracker.md)
asks for, before its session is archived. A ticket that was not in the batch needs a new proposal
(section 3). Each patrol:

1. `list_sessions` (raise `limit` if needed): who waits for the user, who failed. Tell the user each
   one that waits for them or has failed; the ticket of a failed one continues as "Adopting a ticket
   already in flight" (section 3). `needs_input` covers only prompts the app itself shows; a session that
   asked in plain text looks `unread` or `idle`, so compare with the state file.
   Do not rely on the app to wake the master. It continues an idle master only once no session that
   master started is still working, so one session that stops while another works goes unnoticed.
   Reports and the patrol are the signal; `SendMessage` with `notify_when_idle` adds one notice per
   subscription, also for a session this master did not start.
2. A session is silent when two patrols in a row show no report, no new commit on its branch and no
   new event in `list_events`, and the state file does not say it waits for the user. For a silent or doubtful session: read its
   ticket Comments from its branch and `list_events`. If it waits for the user, tell the user.
   Otherwise send one message; if the next patrol still shows nothing, tell the user (about 60
   minutes after the last sign of life). Do not message repeatedly.
3. `git worktree list`, each branch's HEAD and `git status`: uncommitted work, a branch behind
   `main`, a missing worktree.
4. Compare what each session is doing with its approved plan. Drift is a global-review item.
5. Permission modes still match (for a session this master did not start, the state file's value,
   confirmed by the user once); plan usage (section 1).
6. Update the state file.

When a rule changes (the user says so, or this file is edited with the user's agreement), message
every active sub session at once **with the changed text itself**, because the copy in its worktree
is old, and note it in the state file.

## 8. Shared things and evidence

- **Numbering.** The lead master alone allocates ticket ids, ADR numbers and epic numbers, and
  writes each allocation into the state file header before it answers, so a number that exists only
  on an unmerged branch is not given out twice. A new ticket is a stage 4 matter: it belongs to a
  spec that passed stage 3, the user approves it in the master, and the lead then writes the ticket
  file on `main`. An ADR number is reserved for the asking ticket, and the sub session writes the ADR
  on its branch with that number.
- **Shared files.** `AGENTS.md`, `GLOSSARY.md`, `docs/adr/`, `docs/agents/`,
  `.proj.specs/OPEN-QUESTIONS.md`, the epic's spec, traceability and review files, `pyproject.toml`,
  `uv.lock`. A sub session changes any but the last two only where its ticket or brief names the
  edit, or after the master's global review cleared it and, where it changes the ticket's scope, the
  user approved it in that sub session. `pyproject.toml` and `uv.lock` changes travel on the ticket
  branch; when the owning sub session merges `main` (section 9 step 2) and `uv.lock` conflicts, it
  takes `main`'s `uv.lock`, runs `uv lock`, and reruns the gate.
- **No lock.** Test containers have random names and ports. One thing is shared: the test image tag
  `risu-test-sshd`, which `tests/conftest.py` rebuilds on every test run, stage 5 included. Two
  worktrees whose `tests/ssh_host/` differ retag each other's image. Before a batch of two or more
  starts, the master checks whether any ticket in it will change `tests/ssh_host/`; if one will, the
  tag is first made unique per worktree (a change to `tests/conftest.py` inside a ticket the user
  approves), or that ticket runs alone. If the need appears during a batch, the sub session stops
  and reports; the user then approves making the tag unique in that ticket, or the master has the
  other sessions pause their tests while it runs. The master does not release a final gate while
  another session's branch has a different `tests/ssh_host/`, the tag is still shared and that
  session may run tests. `flock` does not exist in this machine's Git Bash.
- **Final gate.** One command under one release, on the gated SHA, on a clean committed worktree
  whose branch contains current `main`: `uv run pytest -n 4 --cov=risu --cov-report=term-missing`. It is
  the one full test run of a ticket and gives the numbers that complete the coverage report table made
  before stage 6; until then only the affected tests run. If a review committee is used, the master
  releases the gate after the committee has agreed. A failure is explained, never rerun until it passes.
  After the merge the suite runs again only if `src/`, `tests/`, `pyproject.toml` or `uv.lock` on `main`
  differ from the gated SHA. Without `-n` the suite runs once after the last ticket of a batch and once
  before a release. The sub session asks for release and names its full HEAD SHA. The master checks: the tree
  is clean at that SHA; the branch contains `main`; stages 6 to 8 are reported, cover the product
  code at that SHA, and every stage 6 or 7 finding has the user's disposition in the ticket's
  Comments; the shared-image rule is met. It answers "released for <full SHA>" or "not released:
  <reason>". The evidence (command, exit status, output, gated SHA, the table) goes into the
  ticket's Comments, ending with "READY TO MERGE at <gated SHA>". The gated SHA is the commit the
  gate ran on, not the later commit that records the evidence. Evidence that exists only in a
  temporary directory does not count.
- Stop only programs you started. Secrets, addresses and personal data stay out of files, commits
  and reports.

## 9. Merging (lead master only, on the user's order in the master session)

One ticket at a time, in the agreed order. One order from the user covers seven things for that
ticket: pushing its branch, opening the PR, merging it, the `done` commit with its push to `main`,
archiving the sub session, removing the worktree, and deleting the merged branch, local and remote.
The master names all seven when it asks. No ticket branch is pushed without that order.

1. `git fetch` and confirm `main` equals `origin/main`; if not, apply the rule in section 3 first.
   Confirm the ticket's last Comments line is
   "READY TO MERGE at <SHA>", that the evidence for that SHA is in the Comments, and that the status
   is `review`. Read the diff against `main` and note the branch tip's full SHA. If any commit after
   the gated SHA touches something other than the ticket file, tell the owning sub session to
   request a new release and rerun the final gate; the master runs no test in a sub session's
   worktree.
2. Trial the merge: `git merge-tree --write-tree main tickets/<id>/<slug>`.
   - Clean, and `main` has not moved since the gate → go on.
   - Clean, `main` has moved, and the incoming changes cannot affect the ticket's code or tests
     (documentation only, for example) → go on; record the reason in the state file and state it to
     the user in the merge request.
   - Otherwise the master tells the owning sub session that the evidence must be rerun. It appends
     "NOT READY: main moved to <SHA>" to the Comments, merges `main` into its branch
     (`git merge --no-commit main`, never a rebase; conflicts with the project
     `resolving-merge-conflicts` skill; the merge commit's message from the project
     `tw-emoji-commit` skill), requests a new release and reruns the final gate.
3. Run the fixed second review on the merge request and ask the user for the order.
4. `git push -u origin tickets/<id>/<slug>`; write the description with the project
   `tw-emoji-pr-note` skill; `gh pr create --base main --head tickets/<id>/<slug> --title "<title>"
   --body-file <utf-8 file>`; then `gh pr merge <number> --merge --match-head-commit <branch tip SHA
   from step 1> --subject "<subject>" --body-file <utf-8 file>`, with subject and body from the
   project `tw-emoji-commit` skill. The main checkout is on `main`, so both skills read
   `git diff main...tickets/<id>/<slug>` instead of HEAD and the staged diff.
5. `git fetch` and `git merge --ff-only origin/main`. Set the ticket to `done` in a commit on `main`
   made with the project `tw-emoji-commit` skill, and push it under the same order.
6. Tell the sub session "merged at <SHA>, you are done". Archive it once it is idle again; the app
   may show the user its own approval card, and refuses a session that is open on screen, pinned or
   working. If it is refused, tell the user; the slot stays counted until it is archived. Archiving
   may already remove the worktree and the ignored files in it, so make sure first that nothing
   needed exists only there. Then `git worktree remove .worktrees/<ticket-id>` (or
   `git worktree prune` if the folder is gone), `git branch -d tickets/<id>/<slug>` and
   `git push origin --delete tickets/<id>/<slug>`.
7. Message every other active sub session: the new `main` SHA, whether it conflicts with their
   branch, and whether their evidence must be rerun (step 2's rule).
8. After an epic's last ticket merges, the master runs the epic close-out of
   [workflow.md](workflow.md). When the batch has ended, delete the patrol and go back to section 3.

## 10. Changing the master

A sub session has exactly one responsible master at a time. The outgoing master stays responsible
for a sub session until that sub session has switched. For everything else (the lead role, stages 1
to 4, uncommitted files, open questions to the user) it stays responsible until the incoming master
sends "you are relieved".

1. The outgoing master makes sure the state file exists and names it. The user runs `/handoff` there
   (the project skill is user-invoked and writes to `.proj.handoffs/`). Besides what
   [runtime.md](runtime.md) asks for, the handoff must contain: the outgoing master's title; the
   current epic and stage; each session's name, ticket and next step; every question or release
   request a sub session is waiting on; every order of the user that is not finished; the rules the
   user set; the merge order; open questions; and which statements are unverified inferences.
2. The incoming master reads it (checking its expiry as [runtime.md](runtime.md) says), gives itself
   a fixed title, and checks reality before trusting the file: session ids come from its own
   `list_sessions`, not from the file; then worktrees, branches, open PRs and ticket Comments. It
   runs in the permission mode the state file records for the sub sessions, or the outgoing master's
   when there are none. Then it messages the outgoing master: "incoming master, title <title>".
   From here until "you are relieved", each of the two masters keeps a one-shot `CronCreate` job 20
   minutes ahead and renews it while it waits for the other or for a sub session. If it fires
   without an answer, that master applies the "has stopped" test below and tells the user.
3. The outgoing master writes that title into the state file header as incoming and tells the
   incoming master anything that changed since the handoff. It tells each sub session the title and
   the `from` address that message carried. The incoming master then messages each sub session.
4. A sub session switches only when it has both messages, in either order, and the incoming one
   carries the address its current master announced. It switches by sending the incoming master the
   line "switched to <title>" followed by anything it still waits for. No other reply is an
   acknowledgement. Until it has both, it answers the claimant "not switched" and tells its current
   master.
5. For each "switched" the incoming master updates that row and tells the outgoing master, which
   stops answering that sub session. A sub session that has not switched after one patrol interval
   is reported to the user; the row of one that failed or was archived passes to the incoming master
   directly. When all have switched, the incoming master creates its own patrol if a batch is
   active, rewrites the header (itself as master and lead, the outgoing master removed) and sends
   "you are relieved". The outgoing master deletes its patrol and tells the user it can be archived.

**With no sub session** steps 3 to 5 reduce to this: the outgoing master records the incoming title
and passes on what changed; the incoming master confirms to the user that the handoff matches
reality, rewrites the header and sends "you are relieved".

An order the user gave the outgoing master to merge, push or start a batch does not carry over: the
incoming master asks again.

**If the outgoing master has stopped.** It counts as stopped when the user says so, or when one
message went unanswered for 20 minutes and `list_sessions`, with a raised `limit`, shows
it failed, not `live`, or absent; the incoming master then tells the user what it saw. It takes over
at once: it rewrites the state file header, naming itself and removing every stopped master, an
incoming one included; rebuilds
the rows from `list_sessions`, `git worktree list` and ticket Comments; looks for a merge left
half-done (an open PR, or a merged ticket not yet `done`); creates its patrol; inspects every session
itself; messages each one "new master, title <title>"; and tells the user which sub sessions have not
switched. A sub session cannot tell a real new master from a session that claims to be one. So a sub
session that gets a new-master message without an announcement from its current master answers
"not switched", tells its current master, and asks the user directly in its own session, in one
line, to confirm or reject the new master. It switches, with the same "switched to <title>" line,
only after the user confirms there. Until then the incoming master's messages are advice and never
a release, and the user is that sub session's contact. A master that comes back after being
replaced reads the state file, finds it is no longer named, and stops acting.

**If the incoming master stops** (same test) before "you are relieved", the outgoing master removes it from the
header and tells the user. It takes back a sub session that had already switched the same way: the
user confirms it in that sub session.

For sessions it did not start, an incoming master gets no automatic wake-up, cannot read their
permission mode from `list_sessions`, and the app may ask the user about every change to their model
or effort.

## 11. More than one master

One master is the normal case. If the user runs several at once:

- The lead master is the one the user names as lead; without a named lead, the master that started
  first. The state file header records it, and the role moves by the steps of section 10.
- A second master adds its own title line to the state file header before it starts anything.
- It starts and reviews its own sub sessions. For a ticket, ADR or epic number, an edit to a shared
  file, or a place in the merge order, it messages the lead. Only the lead merges.
- The limit of 3 sub sessions and the usage threshold are totals across all masters.

## 12. Not yet tried live

Rules above that rest on tool descriptions or on documentation rather than on a run. The first batch
tests them. The master reports what it sees and proposes each correction to the user; it edits this
file only after the user agrees.

- Starting an Opus 5.6 sub session from a Fable 5.2 master, in a folder the master created,
  including the prompt to trust a new folder.
- `set_session_effort` raising a started session to high.
- Message delivery between two desktop sessions, in both directions, starting with the master's
  "begin"; what the app does with a message held because the permission modes differ.
- The automatic wake-up with one and with several sub sessions, and `notify_when_idle`.
- `CronCreate` in both uses: the sub session's one-shot waiting job and the master's patrol.
- `get_usage` giving the percentages section 1 needs.
- `stop_session` on a sub session that is running tests, and `list_events` on a session another
  master started.
- The whole change of master (section 10), with and without sub sessions, including comparing the
  `from` address of a message with an announced one.
- `archive_session` on a session whose worktree the master created by hand.
- Whether a session in `.worktrees/<ticket-id>` loads two copies of `CLAUDE.md`, its own and the
  main checkout's (check with `/memory`). If it does, the copies differ once `main` moves.
- Whether MCP servers the user registered only for the main checkout's folder load in a worktree.
- A Codex or agy review of a large diff (both were run only on short read-only probes: reads work,
  a write is refused), and Codex with effort `"ultra"`.
- `git merge-tree` on this repository's tickets, and `gh pr create` and `gh pr merge` against this
  remote.
