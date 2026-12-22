# RISU

RISU sets up and operates an inference service on a machine the operator reaches over the network, so a class (or one person) gets an authenticated model API without anyone typing commands on that machine by hand.

## Language

### People

**Operator** (操作者):
The person who runs RISU on their own computer to prepare an inference service. The primary Operator is a teacher preparing a shared service for a class; a person deploying for themselves is the same role with a roster of one.
_Avoid_: Admin, user, teacher (when the role, not the person, is meant)

**Key Holder** (金鑰持有人):
A person who receives one API Key from the Key Roster and calls the inference service with it. Never runs RISU.
_Avoid_: Student, client, end user

### The remote side

**Remote Host** (遠端主機):
The machine the inference service runs on, reached by RISU over the network. RISU leaves no resident program of its own on it.
_Avoid_: Server, node, box, target

**Deployment** (部署):
One inference service as it exists on one Remote Host: an Inference Engine serving one model, behind a Gateway, with a Key Roster.
_Avoid_: Instance, setup, classroom service

**Inference Engine** (推論引擎):
The program on the Remote Host that loads the model and answers requests. It is private to the Remote Host; only the Gateway, and RISU's own checks, talk to it.
_Avoid_: Backend, runtime, model server

**Gateway** (認證閘道):
The entry point on the Remote Host that checks an API Key before passing a request to the Inference Engine.
_Avoid_: Proxy, reverse proxy, ingress

**Key Roster** (金鑰名冊):
The list of labelled API Keys a Deployment accepts, one per Key Holder. Every valid key has the same rights; a label only identifies who holds it.
_Avoid_: User list, accounts, class list

**Export** (匯出):
The Operator's explicit request to see an API Key on their own computer. It is the only way a key leaves the Remote Host; no other operation shows one.
_Avoid_: Print, reveal, output

### What the Operator does

**Preflight** (前置檢查):
A read-only check of whether a Remote Host meets the conditions for a Deployment, reporting what is missing. It changes nothing on the Remote Host.
_Avoid_: Health check, doctor, validation

**Verify** (驗證):
A check that an existing Deployment serves what its record says and actually answers a request with a valid API Key, from the Remote Host itself or from the Operator's computer.
_Avoid_: Test, ping, smoke test

**Profile** (設定檔):
A named, non-secret record on the Operator's computer of how to reach one Remote Host and what was last asked of its Deployment. The Remote Host's own record wins when the two disagree.
_Avoid_: Config, host entry, session

**Transport** (傳輸方式):
The means by which RISU reaches a Remote Host to run commands and move files. SSH is the default.
_Avoid_: Connection, channel, driver

### Where hosts come from

**Provider** (算力供應者):
A service that rents out Remote Hosts and can create or stop them on request. GPUtw is the first Provider RISU is expected to support; a Remote Host the Operator already has needs no Provider.
_Avoid_: Cloud, platform, vendor
