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

## Local execution without SSH

- **Question:** Should RISU deploy onto the computer it runs on, through a second Transport?
- **Why deferred:** A server on the Operator's own network is already covered by SSH. Deploying to
  the same computer is a different case nobody needs yet.
- **Evidence:** User mentioned a possible "local server" on 2026-12-22 and accepted SSH-reachable
  local servers as the committed reading.
- **Revisit when:** a real use case needs RISU and the Deployment on one machine. The Transport seam
  exists so this needs no change elsewhere.

## macOS and MLX as a Remote Host

- **Question:** Should a Mac running MLX be a supported Remote Host?
- **Why deferred:** It needs its own Inference Engine, key handling and paths; the reference site
  treats it as a separate script.
- **Revisit when:** the Linux and NVIDIA path is complete and an Operator asks for it.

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
