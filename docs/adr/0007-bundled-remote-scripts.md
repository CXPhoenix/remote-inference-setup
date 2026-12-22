---
status: accepted
date: 2026-12-22
---

# Remote scripts ship inside the RISU package

The Bash that runs on a Remote Host is part of the RISU package, versioned and released with it. It
started from the deployment scripts published by the reference site
<https://llm-classroom-lab.cxphoenix.chatgpt.site/>, and from that point the two evolve separately.

Two alternatives were rejected. Downloading the site's script at run time would make the site a
runtime dependency: an Operator could not know offline what will run as root on their host, and a
change on the site would change RISU's behaviour without a release. Issuing individual commands over
SSH instead of a script would mean rewriting logic the site's scripts have already proven on real
hardware.

## Consequences

- A fix made on the site does not reach RISU, and a fix in RISU does not reach the site. Porting
  between them is manual and deliberate.
- A given RISU version always runs the same remote script, so a report of a failure can be
  reproduced from the version number alone.
- The remote scripts are product code: they are reviewed and tested like the Python around them.
