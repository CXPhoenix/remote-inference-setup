---
status: accepted
date: 2026-12-22
---

# One master session reviews globally; one sub session per ticket; a committee advises

In Claude Code desktop, work is split between a **master** session and one **sub session** per
ticket ([session-coordination.md](../agents/session-coordination.md)). The master holds the global
picture, runs stages 1 to 4, reviews every sub-session request and result against what the sub
session cannot see, and is the only session that merges. A sub session runs the existing decider /
executor / verifier method from stage 5 on. The user still approves plans, scope changes, relaxed
tests and review dispositions personally, in the sub session concerned, and orders every merge in
the master.

The reason is that a session working one ticket sees only that ticket. Several of them in parallel
can each be locally right and together wrong: overlapping files, a decision another ticket already
reversed, a merge order nobody owns. Putting that knowledge in one session, and making it a review
duty rather than an approval power, keeps the user's gates where they were.

A **review committee** (a Claude reviewer, Codex and agy, each alone and blind to the others, each
returning agree / agree after changes / object with evidence) is convened for a sub-session matter
that touches several tickets or is hard to reverse, and whenever reviews disagree, the master's own
requests included. Its result is advice to the user. An objection with evidence is checked, never outvoted, and a tool that fails
counts as not having voted.

## Relation to ADR-0003

[ADR-0003](0003-adversarial-review-fixed-axes-two-rounds.md) says agents do not vote and no arbiter
agent is added. That stays true for the stage 3 adversarial review of a spec, which this decision
does not touch. The committee works on a different object (requests and results of ticket work, and
the master's own requests when reviews of them disagree), it does not decide, and the user adjudicates exactly as before. To keep the two apart, the master's
check is called the **global review**, and "adversarial review" keeps meaning stage 3.

## Considered options

- **One session does everything.** No coordination cost, but tickets run one after another and the
  session's context fills with implementation detail it then has to reason past.
- **Independent sessions per ticket, no master.** Parallel, but nobody holds the merge order, the
  numbering or the cross-ticket consequences, and each session asks the user without knowing what
  the others asked.
- **A master that approves on the user's behalf.** Fast, but it moves the user's gates to an agent,
  which `AGENTS.md` and the app's per-session permission rule both forbid.
- **A master that reviews, with the user still approving.** Chosen.

## Consequences

- A sub session's request for the user's approval now passes up to three reviews first (the master's
  own check, an independent challenger and Codex), so it arrives later and better checked. Of the
  master's own requests, a batch, a ticket breakdown and a merge pass Codex. If Codex fails twice,
  the user is told there was no second review and decides.
- Repository content is read by OpenAI's and Google's tools during those reviews. The master checks
  for secrets, addresses and personal data before each run and does not run the tools when it finds
  any. Session handoffs and the state file, files outside the repository, and the author data in the
  Git history are kept out by instruction only.
- The master is a single point of failure for a batch. The rules therefore give sub sessions a
  timeout that reaches the user, and a takeover procedure that needs the user's confirmation when
  the old master is gone.
- Session state (which session holds which ticket) is local to one machine and not committed. The
  durable record is the ticket's Comments section and the git history.
- The method depends on Claude Code desktop tools. Codex sessions do not take part as masters or
  sub sessions; Codex appears only as a reviewer.
