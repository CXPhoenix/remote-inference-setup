# Open questions

Architecture-level decisions deferred on purpose. Each records why it was deferred, the evidence
behind that call, and the condition that should bring it back. Terms follow
[GLOSSARY.md](../GLOSSARY.md).

## Provider integration (GPUtw first)

- **Question:** How does RISU create, start and stop a Remote Host through a Provider, and where do
  Provider credentials live?
- **Why deferred:** The core needs only a reachable Remote Host. A Provider touches billed resources,
  so it waits until the core flow is stable. Confirmed by the user on 2026-12-22: GPUtw is a
  specialization, not the definition of a Remote Host.
- **Evidence:** GPUtw exposes a public REST API (keys prefixed `gputw_live_`), SSH access to
  instances, persistent storage at `/vault`, and ready-made llama.cpp and vLLM templates
  (<https://github.com/GPUtw-ai/GPUtw-Skill>, read 2026-12-22).
- **Revisit when:** deploy, Verify and Key Roster management work end to end against a plain SSH
  host. It becomes its own epic.

## Finishing a long operation after the connection drops

- **Question:** How does a deployment, model switch or prepare finish on the Remote Host by itself when
  the Operator's connection drops, and how does the Operator follow, cancel or resume it?
- **Why deferred:** It needs rules for progress, cancelling and concurrent runs, and touches the
  Transport and every remote script. Decided by the user on 2026-12-22: until then, an interrupted
  deploy or switch returns the Remote Host to its earlier state, keeping downloaded files and the Key
  Roster, and the Operator runs the command again.
- **Known deviation:** [ADR-0006](../docs/adr/0006-agentless-remote-execution.md) requires long
  operations to survive a dropped connection on their own. RISU does not meet that yet.
- **Revisit when:** the epic that makes deployment results trustworthy has shipped. It becomes its own
  epic.

## One Deployment across both engine families

- **Question:** How do Basalt and the other two Inference Engines come to share one Deployment and one Key
  Roster on a Remote Host?
- **Why deferred:** They keep separate settings and keys. The user left this out of the epic on trustworthy
  deployment results on 2026-12-22; that epic only prevents both from running at once.
- **Known deviation:** The Charter allows one Deployment per Remote Host.
- **Revisit when:** the epic on key rotation and one key per Key Holder starts.

## Automated tests for the prepare scripts and the older-glibc path

- **Question:** How are the three `prepare` scripts, and the path that supplies a newer glibc on Ubuntu
  22.04, tested automatically?
- **Why deferred:** They need large downloads or substitutes and a second test image. The user left
  them out of the epic on trustworthy deployment results on 2026-12-22.
- **Known deviation:** [ADR-0007](../docs/adr/0007-bundled-remote-scripts.md) says the remote scripts
  are tested like the Python around them. What the scripts install, and that path, are not.
- **Revisit when:** the epic on trusted hosts and downloads changes these scripts.

## Linux ARM64 Remote Hosts (GB10)

- **Question:** What does it take to support Linux ARM64 with an NVIDIA GPU, GB10 machines first, next
  to x86_64?
- **Why open:** v0.1.0 was limited to x86_64 on the user's order and its bundled downloads are pinned
  for x86_64 only. The user put GB10 in scope on 2026-12-22 and decided that it is the third
  epic, after the two that repair v0.1.0.
- **Revisit when:** the epic on trusted hosts and downloads has shipped.

## Two linked GB10 machines serving one model

- **Question:** Can one Deployment span two GB10 machines joined by a link cable, and which Inference
  Engines can do it?
- **Why open:** The user will have three GB10 machines and one link cable, and wants to try the
  two-machine form (2026-12-22). It does not fit the current model: a Deployment exists on one Remote
  Host, and RISU reaches one Remote Host at a time. The user decided on 2026-12-22 that it is the
  fourth epic, after a single GB10 machine.
- **Revisit when:** a single GB10 machine works end to end.

## Guided first SSH setup

- **Question:** Should RISU guide the first connection itself: create an SSH key, show the public key to
  place on the Remote Host, and let the Operator confirm the host key fingerprint, so that no separate SSH
  tools are needed? Should it also accept a password for that first login?
- **Why deferred:** The user asked on 2026-12-23 to keep it for a later epic. It is outside the epic on
  trustworthy deployment results, and an Operator can do each step today with the OpenSSH tools.
- **Evidence:** v0.1.0 logs in with SSH keys only and refuses a Remote Host whose host key is not in
  `known_hosts`, with a hint to connect once with `ssh`.
- **Constraints:** Host key verification stays mandatory: the Operator compares the fingerprint, RISU never
  accepts it silently. The Charter forbids storing SSH passwords.
- **Revisit when:** the epic on trusted hosts and downloads starts, or an Operator who does not know SSH has
  to use RISU.

## Package name on PyPI

- **Decided by the user on 2026-12-23:** the package becomes `risu-llm`. The command stays `risu`; the package
  also installs `risu-llm` as a second name for the same command, so that `uvx risu-llm …` works without
  `--from`. Documentation and messages name only `risu`.
- **Why not done yet:** Publishing on PyPI is outside the epic on trustworthy deployment results, and the
  rename would touch files that its tickets are changing.
- **Evidence:** `risu` on PyPI belongs to an unrelated tool for checking Linux systems, last released in
  2024. PyPI removes projects without any function, so a real package was published.
- **Done on 2026-12-23, on the user's order:** the GitHub repository was renamed to `CXPhoenix/risu-llm`, and
  the user published `risu-llm` 0.1.0 on PyPI to secure the name. It is the public v0.1.0 code under the new
  package name with both commands; it was built outside this repository, whose package is still called
  `remote-inference-setup`.
- **Still open:** whether the unrelated tool also installs a command called `risu`.
- **Revisit when:** the next release on PyPI is prepared. The rename in this repository has to land before it.

## Local execution without SSH

- **Question:** Should RISU deploy onto the computer it runs on, through a second Transport?
- **Why deferred:** A server on the Operator's own network is already covered by SSH. Deploying to
  the same computer is a different case nobody needs yet.
- **Evidence:** User mentioned a possible "local server" on 2026-12-22 and accepted SSH-reachable
  local servers as the committed reading.
- **Revisit when:** a real use case needs RISU and the Deployment on one machine. The Transport seam
  exists so this needs no change elsewhere.

## macOS and MLX as a Remote Host

- **Question:** Should a Mac with Apple silicon be a supported Remote Host, and with which Inference
  Engine (llama.cpp with Metal, MLX or another)?
- **Why deferred:** It needs its own Inference Engine, key handling, paths and privileges; the
  reference site treats it as a separate script. On 2026-12-22 the user considered adding it and chose
  GB10 first, with no Mac support for now. A Mac as the Operator's computer is unaffected.
- **Revisit when:** GB10 support has shipped and an Operator asks for it.

## Other Gateways (Nginx, Traefik, Pingora)

- **Question:** Should RISU support a Gateway other than Caddy?
- **Why deferred:** The reference site makes Caddy the default and marks the others as needing audit
  or custom code.
- **Revisit when:** an Operator must reuse an existing Nginx or Traefik on the Remote Host.

## Non-root Remote Hosts

- **Question:** Can RISU work with a non-root account plus sudo?
- **Why deferred:** The inherited scripts assume a root Bash, which rented GPU containers provide.
- **Revisit when:** a self-owned server that forbids root SSH login must be supported.

## Form of the GUI

- **Question:** Is the GUI a desktop window or a local web page?
- **Why deferred:** The GUI is the last interface to be built and only wraps the common path.
- **Revisit when:** the GUI epic starts.

## Managing many Remote Hosts at once

- **Question:** Should one command act on several Remote Hosts?
- **Why deferred:** The primary Operator prepares one shared service for one class.
- **Revisit when:** an Operator routinely runs more than a handful of Deployments.
