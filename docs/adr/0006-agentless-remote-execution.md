---
status: accepted
date: 2026-12-22
---

# RISU is agentless; the Remote Host's files are the truth

RISU leaves no resident program of its own on a Remote Host. Each operation opens a Transport
(SSH by default), uploads and runs a script, reads the result and disconnects. The state of a
Deployment lives in files on the Remote Host; the Profile on the Operator's computer records only
how to reach the host and what was last asked of it, and loses when the two disagree.

The alternative was a resident agent on the Remote Host that the Operator's computer talks to. It was
rejected because the primary Operator is a teacher, not a system administrator: an agent is one more
service to install, upgrade, secure and debug on a rented machine that may be destroyed after class.
Agentless needs only SSH and a root Bash, which every supported Remote Host already has, and it keeps
the layout compatible with Deployments made by the reference site's scripts.

## Consequences

- Every operation pays for a new connection, and nothing on the Remote Host can push an event to
  the Operator. Status is always a fresh question, never a subscription.
- A Deployment can be changed behind RISU's back by anyone with shell access. RISU must read the
  remote state before acting instead of trusting its Profile.
- Long operations such as a model download must survive a dropped connection on their own, and a
  rerun must continue rather than restart.
