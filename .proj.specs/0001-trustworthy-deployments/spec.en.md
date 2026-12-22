# Trustworthy deployments, and keys that stay on the Remote Host

- **Epic:** `0001-trustworthy-deployments`
- **Release:** RISU v0.2.0
- **Matrix:** [traceability.md](traceability.md). The matrix decides which cases exist; the acceptance
  criteria below say how each is judged.

Terms follow [GLOSSARY.md](../../GLOSSARY.md).

## Problem Statement

A teacher uses RISU to give a class one shared model API. Three things have to be true for that to
work, and v0.2.0 guarantees them:

- **What RISU reports is what runs.** After an interrupted deploy or a model change, the Operator needs
  to know which model is being served, and "completed" has to mean the requested one.
- **A failed change does not end the lesson.** If the new model cannot start, the class should get the
  old one back without the Operator repairing the Remote Host by hand.
- **Secrets go only where they are meant to go.** The Operator decides when an API Key appears on
  screen, and a Hugging Face token serves one download.

## Solution

`risu deploy` and `risu switch` report success only after the Remote Host has shown that the requested
model is loaded and that the Gateway checks keys. Until then the Deployment on record stays the earlier
one. When a change fails or the connection drops, the Remote Host goes back to its earlier state and
RISU says so. `risu status` tells the Operator what is really running, even in the middle of an
operation, and `risu stop` always wins.

`risu key` performs the Export: it is the only command that shows an API Key. The Hugging Face token reaches
only the step that downloads a model.

## Definitions

These words have one meaning throughout this spec and its matrix.

Two entries of the glossary are narrower than this spec and are widened once it is accepted: RISU's own
checks, not only the Gateway, talk to the Inference Engine; and Verify also checks that a Deployment serves
what its record says.

- **Engine family**: *classic* (llama.cpp and vLLM, which share one set of saved settings) or *Basalt*.
- **Services**: the Inference Engine and the Gateway of a Deployment, with their child processes and any
  process RISU starts to supervise them.
- **Saved settings**: the Remote Host's record of the last Deployment that passed every check: Inference
  Engine and its executable, model, API model name, context, parallel slots, ports. Basalt has no parallel
  slots; as in v0.1.0 it ignores `--parallel`, which is therefore never a difference there. The executable
  is recorded but is not something the Operator requests, so it is never a difference either.
- **Files of the Deployment**: saved settings, configuration, key file, models, and the records of processes
  and operations. RISU's uploaded or unpacked scripts, lock files and logs are not among them.
- **Same model**: decided by the source of the model. **From Hugging Face**: the repository and file are the
  saved ones, and the requested revision is the saved requested revision or the saved commit (for `deploy`),
  or points now to the saved commit (for `switch`). **From a path on the Remote Host**: the path leads,
  after following links, to the saved location, and the model is intact. A model from one source is never
  the same as a model from the other. Where a v0.1.0 record lacks one of these facts, `deploy` compares
  those it has and says which it could not compare; `switch` treats the model as a different one.
- **Equal settings**: the same model, and every other requested setting equal to the saved one.
- **Intact**: said of the saved model and executable: they exist, and the size and modification time of the
  model recorded when it was loaded are unchanged; for a directory, those of its configuration, tokenizer
  and weight files. Where a v0.1.0 record lacks these, existing is enough.
- **Operation**: a run of `deploy`, `switch`, `restart` or `stop` on the Remote Host.
- **Earlier state**: the saved settings, and whether the services were running, at the moment an operation
  started. A Remote Host with no saved settings has "no Deployment" as its earlier state. After an
  unfinished operation, it is the earlier state that operation recorded when it started, except that
  services kept under AC-27 count as running.
- **RISU process**: a process that the Remote Host's records show RISU started, matched by process id, start
  time and program, or one that runs as root and carries the mark which RISU gives every service it starts
  and which child processes inherit. A v0.1.0 Basalt record holds only a process id; there the match is
  process id, program, and RISU's own configuration path in the process's arguments. Anything else is a
  **foreign process**.
- **Leftover services**: RISU processes of an engine family that has no saved settings, while no operation
  is running or unfinished.
- **Unfinished operation**: an operation that was killed, or cut off by a restart of the Remote Host, before
  it reached an end state this spec describes.
- **Usable key file**: it holds one line of letters, digits, `-` and `_`. A file that is missing, empty or
  anything else is **unusable**.
- **Checks**:
  1. **Process check**, made for each port: the expected RISU process, not a foreign process, listens on it.
  2. **Model check**: the Inference Engine reports that loading has finished and which model file or
     directory and API model name it serves, and both equal the expected settings. The context and
     (llama.cpp and vLLM) parallel slots that its RISU process was started with equal them too. Engines
     round or divide these two values, so the figures they report are not compared.
  3. **Key check**: on both the model list and the chat path, the Gateway answers 401 to a request without
     a key and to one with a wrong key; it answers 200 to a model-list request with the valid key and 404 to
     a path outside the API; and the Inference Engine's own port refuses a chat request with a wrong key.
  4. **Reply check**: a chat request with the valid key returns a message with non-empty content, not only
     reasoning text, within 300 seconds. It allows 512 tokens and asks for no reasoning where the
     Inference Engine offers that. If only reasoning text came back, the failure message says so.
- **Where the reply check goes**: while an operation starts services, it goes to the Inference Engine before
  the Gateway is started, so that requests from Key Holders cannot delay it. On running services it goes
  through the Gateway.
- **No answer**: in the model or key check, a request gets no HTTP answer within 30 seconds although the
  expected process listens on the port. While an operation starts services, RISU asks again until
  loading has finished, up to the limit of AC-21; after that, no answer is a failed check. On running services
  it is reported as such, because a busy service is not a broken one.
- **Open Gateway**: a RISU Gateway that answers a request without a key, or with a wrong key, with any
  HTTP status other than 401. No answer is not an open Gateway.

## User Stories

1. As an Operator, I want `deploy` and `switch` to succeed only when the requested model is loaded and
   answering, so that I can trust the result in front of a class.
2. As an Operator, I want to run the same `deploy` again without disturbing a healthy service, so that
   rerunning is always safe.
3. As an Operator, I want `deploy` to refuse settings that differ from the existing Deployment and show
   me the `switch` command, so that I never replace a model by accident.
4. As an Operator, I want `switch` to keep the API model name unless I give another, so that Key Holders'
   programs keep working.
5. As an Operator, I want a failed change to bring the old model back, so that the class can go on.
6. As an Operator, I want a clear report of both errors when the old model cannot come back either, so
   that I know nothing is being served and why.
7. As an Operator, I want the Remote Host to go back to its earlier state when I press Ctrl+C or lose the
   connection, so that I am not left with half a Deployment.
8. As an Operator, I want `risu stop` to work while an operation is running, so that I can always take the
   service down.
9. As an Operator, I want `risu status` to say what is really running, so that I can decide what to do.
10. As an Operator, I want RISU to recover after the Remote Host restarts, so that I do not have to delete
    files there by hand.
11. As an Operator, I want RISU to refuse when another program or another Deployment is in the way, and to
    name it, so that I can deal with it.
12. As an Operator, I want API Keys shown only when I run `risu key`, so that nothing leaks while I am
    projecting my screen.
13. As an Operator, I want RISU to replace a lost key file and warn me, so that I can hand out the new key
    and carry on.
14. As a Key Holder, I want my API Key to stay valid across reruns, model changes, restarts and failed
    changes, so that I set up my program once.
15. As an Operator, I want my Hugging Face token used for the download only, so that it does not stay on a
    rented machine.
16. As an Operator, I want text from a Remote Host to be harmless to my terminal, so that I can connect to
    a machine I do not fully trust.
17. As an Operator with a v0.1.0 Deployment, I want v0.2.0 to take it over, so that I can upgrade without
    starting again.
18. As a maintainer, I want the main path tested through the real CLI for all three Inference Engines, and
    the other guarantees at the seams named below, so that a later change cannot quietly break them.

## Acceptance Criteria

"Each Inference Engine" means llama.cpp, vLLM and Basalt, each shown separately. Exit statuses keep their
v0.1.0 meaning: 0 done, 1 the Remote Host reports failure, 2 rejected locally or the result could not be
obtained. Numbers are permanent and not in reading order.

### Deploy and switch

- **AC-01** For each Inference Engine, a first `deploy` exits 0 if and only if all four checks passed
  against the requested settings and the settings were then saved. A first `deploy` that names no model
  exits 1 and changes nothing.
- **AC-02** A first `deploy` without `--name` uses the API model name `class-llm`. The completion message
  of `deploy` and `switch` states the API model name.
- **AC-03** `deploy` with equal settings, on a Deployment that passes the process, model and key checks and
  whose service processes meet AC-49, exits 0 after the reply check and leaves both services running with
  unchanged process ids. An option that was not given counts as equal, except `--engine`, which defaults to
  llama.cpp as in v0.1.0. Nothing is downloaded, even if the named branch of the model repository has moved.
- **AC-04** `deploy` with equal settings, when no condition of AC-05 holds but the model or key check gets
  no answer or the reply check fails, exits 1, says that the service was left running, and leaves both
  process ids unchanged.
- **AC-05** `deploy` with equal settings restarts the services, and says why, when any of these holds: a
  service is not running, or its process does not listen on its port; the model check or the key check fails
  for a reason other than no answer or an open Gateway (AC-19); a service process does not meet AC-49. It
  then ends as AC-01, or on failure as AC-13, AC-15 or AC-16.
- **AC-06** `deploy` with a different model or any other given setting that differs from the saved settings
  of the same engine family exits 1, changes no service or file of the Deployment, and lists each difference
  as saved and requested value. It prints a `risu switch` command that performs the change, with the
  connection options, `--engine`, model options and changed settings, preceded by `risu stop` if a service
  is running and the saved model or executable is not intact. If the model is not among the differences, the
  command names the saved commit as `--revision`, or, where no commit is saved, the path by which the model
  was requested as `--model-path`. If the engine differs and no model was given, it prints no command and
  says to add `--engine` with the saved engine or to name a model for the other one.
- **AC-64** In a printed `risu switch` or `risu stop` command, a value with a character outside ASCII
  letters, digits and `._/:@+=-` is enclosed in single quotes, so that the command works in PowerShell and
  in a POSIX shell. If a value from the Remote Host contains any character outside that set, or a value from
  the Operator contains a straight or curly quotation mark, RISU prints no command and describes the change
  in words.
- **AC-07** For each Inference Engine, `switch` to another model or other settings exits 0 if and only if
  all four checks passed against the requested settings and these were then saved. It uses the executable
  that is installed now. `--engine` defaults to llama.cpp as in v0.1.0.
- **AC-08** `switch` between llama.cpp and vLLM meets AC-07 and, on failure, AC-13, AC-15 or AC-16.
- **AC-09** `switch` without `--name`, `--context` or `--parallel` keeps the saved value of each. If it
  names the saved repository and file without `--revision`, it uses the saved requested revision. If the
  requested revision is the saved commit itself, the saved requested revision is kept; another name for that
  commit is saved without a restart. `--revision` without `--repo` is rejected locally.
- **AC-10** `switch` with equal settings behaves as `deploy` does in AC-03 to AC-05. If the saved model or
  executable is not intact, the settings never count as equal: `switch` obtains the model again and uses the
  executable that is installed now.
- **AC-11** Before `switch` stops or starts a service, it has downloaded the new model, checked the new
  settings, validated the new Gateway configuration, checked both ports and, if a service is running,
  confirmed that the saved model and executable are intact. If any of these fails, `switch` exits 1 and
  every service that was running keeps its process id. If the saved model or executable is not intact, the
  message says so and names the commands of AC-59.
- **AC-12** Downloading another revision of the same file from the same repository leaves the file in use
  unchanged on disk, during the download and after a successful `switch`.
- **AC-58** For the engine family a command acts on: `switch`, `restart` and `verify` without saved
  settings, and `stop` with no saved settings, no leftover services and no running or unfinished operation,
  exit 1 with "no Deployment" and change nothing. If there are leftover services, the message names `risu
  stop`. If the other engine family has a Deployment, the message says so and names the `--engine` option
  that reaches it.
- **AC-59** `restart` stops the running services, starts the saved model with the saved executable and exits
  0 if and only if all four checks pass against the saved settings. Before it stops or starts a service, it
  has confirmed that the saved model and executable are intact and has validated the Gateway configuration.
  If this fails, it exits 1 and every service that was running keeps its process id; if the model or
  executable is not intact, the message names `risu switch`, preceded by `risu stop` if a service is
  running, and for a missing llama.cpp or vLLM executable `risu prepare` first. The same holds for `deploy`
  under AC-05.

### Failure and return to the earlier state

- **AC-13** For each Inference Engine, when `deploy` or `switch` on a Deployment whose two services were
  both running in its earlier state fails after a service was stopped or started, the Remote Host returns to
  its earlier state: saved settings unchanged, the earlier model passing all four checks, the API Key
  unchanged (except as in AC-45), downloaded files kept. The command exits 1, gives the reason and says that
  the earlier model is back.
- **AC-14** When a first `deploy` fails, no service it started is running, no saved settings exist, and
  downloaded files and the API Key are kept. The next `deploy` can use a different model.
- **AC-15** When `deploy` with equal settings, or `switch`, fails and both services were stopped in its
  earlier state, they stay stopped with the saved settings unchanged. The message names `risu restart`, or
  the commands of AC-59 if the saved model or executable is not intact.
- **AC-16** When `deploy` with equal settings, or `switch`, fails after it stopped or started a service, and
  only one of the two services was running in its earlier state, RISU starts the saved model once, as in
  AC-13.
- **AC-17** Returning to the earlier state is tried once, with the saved executable. If the earlier model
  then fails the process, model or key check, all services are stopped, the saved settings and the API Key
  are kept, and the command exits 1 and shows both the original error and the error from the return.
- **AC-18** If, on return, the earlier model passes the process, model and key checks and only the reply
  check fails, the services keep running and the command exits 1 with the original error and a warning
  about the reply check.
- **AC-19** When `deploy`, `switch` or `restart` finds an open Gateway of its own Deployment, before or
  after its change, it stops all services of that Deployment, does not return to the earlier model, keeps
  the saved settings and exits 1 with that reason. Except for the refusals of AC-67, this criterion takes
  precedence over AC-03 to AC-05, AC-11, AC-27 and AC-59, and the open Gateway is looked for before any
  download.
- **AC-20** When `restart` fails after a service was stopped or started, all services it started are
  stopped, the saved settings and the API Key are kept, and it exits 1 with the reason. It does not try
  again. If only the reply check fails, the services keep running and it exits 1 with a warning.
- **AC-21** A model that has not finished loading within the limit counts as failed: 15 minutes for
  llama.cpp and vLLM, 30 minutes for Basalt. Returning to the earlier model has its own limit of the same
  length.

### Interruption

- **AC-22** When the SSH session of a running `deploy` or `switch` ends on the Remote Host before all four
  checks have passed, whether through Ctrl+C, a closed window or a dropped connection, then within 60
  seconds any download or installation step has ended. If no service had been stopped or started, every
  service that was running keeps its process id. Otherwise the return to the earlier state begins within the
  same 60 seconds, a stopping service still has the grace period of AC-30, and the operation ends in the
  state AC-13 to AC-19 describe for a failure. The return completes without the SSH session, and afterwards
  no RISU process but the services remains. This holds in each phase: tool installation, download, stopping
  the old services, engine loading, Gateway start and checks.
- **AC-23** Once all four checks have passed, the new Deployment stays and its settings are saved, whether
  or not the Operator is still connected. If they cannot be saved, the operation counts as failed (AC-13 to
  AC-16).
- **AC-24** When the SSH session of a running `restart` ends, the restart continues to its normal end:
  the saved model running, or AC-20.
- **AC-25** If the connection is lost while an operation runs, RISU exits 2 and says that the result is
  unknown and to run `risu status`. It does not say that the Remote Host could not be reached. On a lost
  connection or Ctrl+C during `prepare`, it exits 2 and says to wait a minute and run `risu prepare` again;
  during `status`, `verify`, `key` or `preflight`, it exits 2 and says that nothing was changed. No message
  promises that an interrupted `deploy`, `switch` or `prepare` continues by itself.
- **AC-66** When the SSH session of a running `prepare` ends, its work ends and other commands are no longer
  refused because of it within 60 seconds.
- **AC-26** On Ctrl+C during `deploy` or `switch`, RISU exits 2 and says that a change that was not yet
  complete is undone on the Remote Host, that this can take as long as loading the earlier model, and to run
  `risu status`.
- **AC-27** `status` reports an unfinished operation. The next `deploy` or `stop`, or `switch` or `restart`
  when saved settings exist, restores any system file the unfinished operation had temporarily replaced, and
  removes the processes it started. `stop` removes them at once; the others do so after their own
  preparation and before they stop or start a service, so that a command refused under AC-67, or failing
  under AC-11 or AC-59, removes nothing. Services that pass the process, model and key checks against the
  saved settings are kept. `verify` and `key` work against the saved settings.
- **AC-28** After a `deploy` or `switch` was interrupted while it installed its own tools or downloaded a
  model, the same command completes without manual cleaning, does not download again a file that was already
  complete, and continues a partly downloaded model file instead of starting it over.
- **AC-60** When the SSH session of a running `stop` ends, the stop continues to its normal end. On Ctrl+C
  during `restart` or `stop`, RISU exits 2, says that the operation continues on the Remote Host, and
  names `risu status`.

### Stop and simultaneous commands

- **AC-29** `stop` stops all services of the Deployment, exits 0 only when none of their processes remains
  and both ports are free of them, and keeps models, saved settings and API Key. Run again, it exits 0.
- **AC-30** A service process that does not end on request within its grace period (45 seconds for llama.cpp
  and vLLM, 60 seconds for Basalt, 45 seconds for the Gateway) is ended by force with its child processes.
  If one still exists 10 seconds later, the command, whichever it is, starts no service, not even to return
  to the earlier state, exits 1 and names it.
- **AC-31** `stop` during a running `deploy`, `switch` or `restart` of the same engine family, including a
  return to the earlier state, ends with all services stopped and the saved settings from before that
  operation. It exits within 180 seconds. After it exits 0, the interrupted operation starts no service,
  ends within 60 seconds, exits 1 and says it was stopped by `risu stop`. If the operation had already saved
  its settings, those stay and it may exit 0. A `stop` during another `stop` ends as AC-29 and AC-30
  describe. A `stop` never affects an operation of the other engine family.
- **AC-32** `stop` stops leftover services, or what an unfinished operation left, when there are no saved
  settings, and exits 0.
- **AC-33** While a `deploy`, `switch`, `restart`, `stop` or `prepare` runs, for either engine family,
  `deploy`, `switch`, `restart`, `verify`, `key` and `prepare` exit 1 without changing anything, and name
  what is running and its start time. `preflight` and `tunnel` still work. This also holds, for `stop` too,
  against an operation that v0.1.0 started and that holds its lock. A running `status`, `verify` or `key`
  holds nothing up. If the Remote Host has no means to enforce this, the refused commands do not run at all
  and say what is missing.
- **AC-65** Commands that overlap in time never run each other's incomplete or replaced scripts: each run
  executes exactly the scripts of its own RISU version.
- **AC-61** `stop` during a `prepare` stops the Deployment's services as in AC-29 and leaves the `prepare`
  running.

### Status, Verify and records

- **AC-34** `status` exits 0 if it could determine the state, and prints exactly one of these conclusions,
  the first that applies: *operation in progress*; *unfinished operation*; *leftover services*; *stopped*
  (neither service runs); *partly running* (one service runs, or a service does not listen on its port);
  *not answering* (no answer in the model or key check); *running a different model or settings than saved*;
  *key check failed* (also when the key file is unusable, so that an earlier check could not be made);
  *running* (process, model and key checks pass). It exits 1 with "no Deployment" when there are no saved
  settings, no leftover services and no running or unfinished operation, and exits 1 with the reason when it
  cannot determine the state.
- **AC-35** `status` shows the saved model and, when an Inference Engine is running and can be asked, the
  model it has loaded; otherwise it says why that is unknown. It names a foreign process that holds one of
  the ports, and says when the key file is unusable. Whatever the conclusion, it says when the Gateway is
  open and then names `risu stop`. Otherwise it names the command to run next: `risu stop` for leftover
  services; for an unfinished operation, `risu stop` if that operation was a stop or no saved settings
  exist, and `risu restart` otherwise; `risu restart` for partly running, different model or settings, and a
  failed key check; for not answering, `risu status` again because the service may be busy, and `risu
  restart` if it stays so. Where it would name `risu restart` but the saved model or executable is not
  intact, it names the commands of AC-59.
- **AC-63** `status` shows, also when there is no Deployment, the last `deploy`, `switch` or `restart` that
  is no longer running, and a `stop` that ended after it: which it was, the model it was for, when it ended,
  the reason if it failed, including the error from a failed return, and whether it replaced the API Key and
  so made every earlier one invalid. The outcome is the first of these that applies: stopped by `risu stop`;
  not finished; completed; no service was touched; returned to the earlier model; left running although only
  the reply check failed; no working service. A command refused under AC-67 leaves this record unchanged.
  Without a record, as after v0.1.0, it says that none exists.
- **AC-36** `status` works while an operation runs, and creates, changes or deletes no file of the
  Deployment.
- **AC-37** `verify` exits 0 if and only if all four checks pass against the saved settings. Otherwise it
  exits 1 and names the failed check. It never changes a service. For an open Gateway it names `risu stop`;
  for an unusable key file it names `risu restart`.
- **AC-38** A record whose process id now belongs to another process counts as "not running" in every
  command. RISU never signals that process, and no manual cleaning is needed.
- **AC-39** Before `deploy`, `switch` or `restart` changes anything, a foreign process on either port makes
  it exit 1, naming the port and the process id and program, or saying that the Remote Host does not show
  them. The services and saved settings are unchanged; if the Deployment's own Gateway is running, the
  message names `risu stop`. `verify` exits 1 in the same way. `stop` still stops the Deployment's own
  services.
- **AC-67** Refusals take precedence over every other criterion and are checked in this order; the first
  that applies decides the message: another command running (AC-33); `--engine` needed (AC-62); unreadable
  saved settings (AC-68); no Deployment (AC-58); services of the other engine family (AC-40); a foreign
  process (AC-39); a first `deploy` without a model (AC-01); different settings (AC-06).
- **AC-68** If saved settings exist but cannot be read, `deploy`, `switch`, `restart`, `verify` and `key`
  exit 1, say so, name the file, say that moving it away allows a first `deploy`, and change nothing;
  `status` exits 1 and says so; `stop` still stops the RISU processes.
- **AC-40** `deploy`, `switch` and `restart` exit 1 without changing anything when services of the other
  engine family are running, and print the `risu stop` command that stops them.
- **AC-41** `deploy` first stops leftover services of its engine family and then proceeds as a first
  `deploy`.
- **AC-62** When both engine families have saved settings, leftover services, or a running or unfinished
  operation, `status`, `verify`, `restart`, `stop` and `key` without `--engine` exit 1 and say that
  `--engine` is needed; with it they act on that family only. When only one family has any of these, they
  act on it.

### Keys, token and terminal

- **AC-42** The output of every command other than `key`, on success and on failure, contains no API Key and
  no key used between the Gateway and the Inference Engine. `deploy` and `switch` name `risu key` in their
  completion message.
- **AC-43** `risu key` prints the API Key, and nothing else, on stdout and exits 0 when saved settings and a
  usable key file exist. Without saved settings it exits 1 with "no Deployment", with or without `--engine`.
- **AC-44** For each Inference Engine, if the key file is usable, the API Key is byte-identical before and
  after: a first `deploy`, `deploy` again, `switch`, a failed `switch`, `restart`, `stop` followed by
  `restart`, and an interrupted `deploy` or `switch`.
- **AC-45** If the key file is unusable, a first `deploy` creates a new key. While saved settings exist,
  `deploy` with equal settings, `switch` and `restart` create one too, start the services with it and warn
  that every key handed out earlier is invalid and that `risu key` shows the new one. In every case an
  unusable file that is not empty is kept under another name. `risu key` exits 1 and names `risu restart`.
  The new key is saved only once the running services have been stopped, so a `switch` that ends under AC-11
  leaves the key file as it was. If a `switch` fails later, the earlier model returns with the new key.
- **AC-46** While any RISU command runs and while the services run, no process on the Remote Host has an API
  Key, or a key used between the Gateway and the Inference Engine, in its command-line arguments.
- **AC-47** Immediately before each request that carries an API Key, or the key used between the Gateway and
  the Inference Engine, RISU has made the process check for the port that receives it, and it passed.
- **AC-48** RISU's own requests to the Remote Host's loopback address go there directly, whatever proxy
  settings the environment or the user's configuration files contain.
- **AC-49** `HF_TOKEN` is in the environment only of the model download step and the RISU processes that
  hand it to that step. No service process and no installation step has it. It is in no process's
  command-line arguments and in no output, and RISU writes it to no file on the Remote Host.
- **AC-50** All text from a Remote Host that RISU prints, on stdout or stderr, on any path including errors,
  has every C0 and C1 control character and DEL removed except newline, carriage return and tab. Where RISU
  puts a single value from a Remote Host (a path, model name or program name) into a line or command of its
  own, those three and invisible Unicode formatting characters (category Cf) are removed as well.

### Upgrade, tests and release

- **AC-51** On a Remote Host with a healthy v0.1.0 Deployment, for each Inference Engine, `status`,
  `verify`, `key`, `restart`, `deploy` with the same options, `switch` and `stop` of v0.2.0 meet their own
  criteria with no manual step, and the API Key is unchanged. `deploy` may restart the services once. A fact
  that cannot be read from a v0.1.0 process or record is left out of the checks, and `status` says so.
- **AC-52** On a Remote Host with a v0.1.0 Deployment whose running model differs from the saved settings,
  `status` reports the difference and `risu restart` ends with the saved model running or with AC-20.
- **AC-53** The default test run covers, through the installed `risu` command against an sshd container
  and for each Inference Engine: first deploy, same deploy again, deploy after an interruption, successful
  switch, failed switch with return, restart and stop, asserting after each step that the API Key is
  unchanged.
- **AC-54** The project's coverage command counts Python code that runs in the `risu` child processes; its
  report shows neither the CLI module nor the deployment core module at 0%.
- **AC-55** The record of bundled third-party scripts holds, for each, the hash as obtained and the hash as
  shipped, and a test fails when any shipped script differs from its recorded hash.
- **AC-56** After the last ticket is merged and before the v0.2.0 tag is created, on a rented RTX 5090
  Remote Host named and approved by the user, and with two real models per Inference Engine: first deploy,
  same deploy again, switch, failed switch with return, restart and stop pass for each of the three.
- **AC-57** v0.2.0 is released with a Git tag. The README installs from that tag, no longer says that
  `deploy` prints the key, and describes interruption as AC-22 and AC-25 do. No message from a remote script
  names an earlier RISU version. The release note states that keys are no longer printed, that Basalt
  `deploy` refuses different settings, that `switch` keeps the model name, and that v0.1.0 users should run
  `risu restart` once, follow the command `risu status` names if it reports a difference, and not use v0.1.0
  on the same Remote Host any more.

## Implementation Decisions

- **One rule for success.** The four checks are defined once per engine family and used by `deploy`,
  `switch`, `restart`, `verify`, the return to the earlier state and `status` (which skips the reply
  check). The API model name alone never identifies a model.
- **Where the loaded model is read.** Each supported Inference Engine can report the path of its loaded
  model over loopback to a caller with a valid key; llama.cpp and Basalt through their properties endpoint,
  vLLM through its model list. This comes from the sources of the pinned versions and is confirmed on a real
  host by AC-56. Context and parallel slots are read from the started process: from its arguments, or for
  Basalt from the configuration file it was started with. Every start gets its own configuration file, which
  is never rewritten. Different revisions of a downloaded file never share a path.
- **Order of a change.** Record the operation and its earlier state as the first step, before anything is
  installed or downloaded. Prepare and check everything that can be checked while the old services run. Stop
  the old services; start the Inference Engine; make its process, model and reply checks; start the Gateway;
  make its process check and the key check; save the settings; record the outcome. On a return and in
  `restart`, a failed reply check does not end this sequence. New configuration is written beside the
  current one until then.
- **Returning is independent of the Operator.** The return works from the saved settings, regenerates the
  configuration from them, and needs nothing from the SSH session. It runs for minutes after the SSH session
  has ended and then exits, so nothing resident remains and
  [ADR-0006](../../docs/adr/0006-agentless-remote-execution.md) still holds in that respect.
- **Known deviation from ADR-0006.** That ADR requires long operations to survive a dropped connection on
  their own. This epic deliberately does not deliver that: an interrupted change goes back, and an
  interrupted `prepare` ends. Its other requirement, that a rerun continues, is met by AC-28 for `deploy`
  and `switch`. The decision and its revisit condition are in [OPEN-QUESTIONS.md](../OPEN-QUESTIONS.md),
  "Finishing a long operation after the connection drops".
- **No heartbeat.** If the network fails silently, the Remote Host may not notice before the work is
  finished. The result then stays (AC-23). A heartbeat would cancel long loads on a short network fault.
- **One operation at a time per Remote Host.** Both engine families and `prepare` share one lock, and an
  operation also takes the locks that v0.1.0 used. `status`, `verify` and `key` do not hold it. `stop` does
  not wait for it: it leaves a stop request for its engine family, which the running operation must honour
  during downloads and before it starts any service.
- **Name handling.** The core no longer fills in a default API model name for an existing Deployment; the
  Remote Host's saved name applies. Only a first `deploy` uses the default.
- **Saved settings.** The Basalt record gains the model source, the requested revision and the commit.
  Records of both families gain the facts that decide "same model". v0.1.0 records are accepted as they are
  and completed by the next operation that loads the model.
- **Known deviation from the Charter.** The Charter allows one Deployment per Remote Host. Across the two
  engine families this epic only prevents both from running at once; two sets of saved settings can remain.
  See [OPEN-QUESTIONS.md](../OPEN-QUESTIONS.md), "One Deployment across both engine families".
- **Model storage.** Basalt models downloaded from Hugging Face are stored per commit, as llama.cpp and
  vLLM models already are. RISU does not delete old revisions, so a change of revision needs disk space for
  both.
- **Load limits, the reply limit and the grace periods** are inputs of the remote scripts so that tests can
  shorten them. The CLI does not expose them, and one test asserts the default values.
- **Bundled scripts.** The deployment script that came from the reference site is changed in place, which
  [ADR-0007](../../docs/adr/0007-bundled-remote-scripts.md) foresees. That ADR also asks for tests of every
  remote script. This epic deviates for what the `prepare` scripts install; their lock, interruption and
  messages are tested. See [OPEN-QUESTIONS.md](../OPEN-QUESTIONS.md), "Automated tests for the prepare
  scripts and the older-glibc path".
- **Architecture.** New code adds no assumption that the Remote Host is x86_64.
- **Exit statuses.** No new exit status is introduced. "Failed and returned" and "failed and nothing
  running" are both 1 and are told apart by the message and by `status`.

## Testing Decisions

- **What a good test does.** It runs the installed `risu` command against a real sshd container and judges
  exit status, output and what can be observed on the container: processes, ports, files, and what the
  Gateway answers. It does not read RISU's internal functions or file formats, except for the v0.1.0
  records and processes that the upgrade tests need as a starting point.
- **Seams.** All existing: the CLI (primary), the Transport (interruption and lost connection) and the
  remote script (load limits, states the CLI cannot produce). No new seam is added.
- **Stand-ins.** Inference Engines and `nvidia-smi` are stand-ins; sshd, Caddy and uv are real. The
  llama.cpp, vLLM and Basalt stand-ins report which model they loaded, and can be told to load slowly, exit
  at start, never finish loading, stop answering, accept a wrong key, or fail the reply. They are installed
  when a container starts, so the shared test image does not change. Tests that change a Remote Host use
  their own container. Only tests that need a Gateway that is open or lets other paths through (AC-05,
  AC-19, AC-35, AC-37) replace Caddy, through the remote script seam.
- **Short-lived processes.** For AC-46 and AC-49 a stand-in delays its answer, and every process is inspected
  while the request or download is under way.
- **Model repository.** The Hugging Face Hub is a stand-in too. It runs in the container, is reached through
  the environment of the container's SSH sessions, and serves two revisions of a small model, so that a
  branch can move and a download can be slowed, counted and interrupted.
- **Ctrl+C** is sent to a `risu` process in a console of its own, so that the test also works on Windows.
- **Wording of tests.** Names, comments and assertions state the guaranteed behaviour. A regression test
  lands in the same pull request as its fix.
- **Remote scripts have no coverage number.** Each ticket's coverage report lists, for them, which test
  covers which acceptance criterion. There is no minimum coverage percentage.
- **Real host.** AC-56 is the only criterion that needs one. It loads six models that the user approved,
  read-only.
- **Prior art.** The Basalt end-to-end test, the dropped-connection test of the Transport, and the
  container fixtures.

## Out of Scope

- Everything that belongs to the epic on trusted hosts and downloads, which comes second. The
  [README](../../README.md) lists the downloads that RISU does not check.
- ARM64 (GB10) and two linked GB10 machines. Third and fourth epics.
- Finishing an operation on the Remote Host after the connection drops.
- Rotating keys and one key per Key Holder.
- What `prepare` does to an Inference Engine that is already installed, and automated tests of what the
  `prepare` scripts install and of the path for older glibc versions.
- Preflight conditions that are looser than those of `deploy`; the gap in the test that Preflight leaves no
  files; the two definitions of a passed Preflight in the CLI and the core.
- One Deployment across both engine families: changing between Basalt and the others still changes the key
  and can leave two sets of saved settings. As in v0.1.0, commands then need `--engine`.
- Options for other ports or bind addresses; changing the default `--engine` of `switch`.
- PyPI, English and Japanese messages, macOS as a Remote Host.

## Further Notes

**Costs.** The user was told of these on 2026-12-22 and raised no objection.

- A failed change interrupts service for the failed load plus the reload of the earlier model: at the
  limits, about 30 minutes for llama.cpp and vLLM and about one hour for Basalt, plus the checks.
- Another revision of a Basalt file needs disk space for both, because the old file is kept.

**Limit of the guarantee.** The checks hold at the moment a RISU command makes them. RISU leaves nothing
running but the services ([ADR-0006](../../docs/adr/0006-agentless-remote-execution.md)), so this epic
guarantees nothing about the time between two commands. That is considered together with key rotation.

**Preparing an engine again.** An interrupted `prepare` can leave the Inference Engine executable unusable.
Run `prepare` again before `restart` or `switch`.

**Decided while writing, not asked separately.** These follow from the interview but were not put to the
user one by one.

- After a lost connection either model may be running; `status` tells which, and how the last operation
  ended (AC-63).
- `status` exits 0 for an unhealthy Deployment (AC-34). No new exit status is introduced.
- `switch` to identical settings does not reload the model. A moved branch is ignored by `deploy` and
  followed by `switch` (AC-03, AC-10).
- If only one of the two services was running, a failed change starts the saved model once (AC-16).
- A failed `restart` stops everything and is not retried, unless only the reply check failed (AC-20).
- `restart` and `stop` continue after a disconnect (AC-24, AC-60).
- An unfinished operation is tidied by the next command that changes the Deployment (AC-27).
- A service that does not end is ended by force (AC-30). `stop` leaves a `prepare` running (AC-61).
- `key` is refused during an operation, and commands refuse to run where the Remote Host cannot enforce one
  operation at a time (AC-33).
- A wrong key that does not get 401 counts as an open Gateway, and one found before a change stops the
  services (AC-19).
- The limits of 60 and 180 seconds (AC-22, AC-31).
- A local model file that was changed in place counts as another model: `deploy` refuses it, `switch` needs
  `risu stop` first, and `restart` does not load it (AC-06, AC-11, AC-59).
- While services start, the reply check runs before the Gateway opens. A running service that is too busy to
  answer is left running (AC-04).
- An interrupted `prepare` ends within 60 seconds (AC-66).
- A newly installed executable is used from the next `switch` to other settings (AC-07).
- `stop` is refused while an operation started by v0.1.0 is still running (AC-33).

**Review files.** A review file is committed once everything it describes is resolved on `origin/main`.
Until then, committed documents state guaranteed behaviour only. This is an exception to the pipeline rule
that review files are committed as they are written.
