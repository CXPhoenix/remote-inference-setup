# Traceability matrix: `0001-trustworthy-deployments`

Maps `{type × field × boundary}` to expected behaviour and acceptance criterion. Terms and criteria are
defined in [spec.en.md](spec.en.md). A row applies to llama.cpp, vLLM and Basalt unless it names one.
"Unchanged" refers to both service processes and the saved settings.

## 1. Command × state of the Remote Host before it

| Type | Field: state before | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| `deploy` | no Deployment | checks pass | Deployment on record, exit 0 | AC-01, AC-02 |
| `deploy` | no Deployment | no model named | exit 1, nothing changed | AC-01 |
| `deploy` | no Deployment | fails | no service, no saved settings, files and key kept | AC-14 |
| `deploy` | healthy | equal settings | unchanged, exit 0 | AC-03 |
| `deploy` | healthy | equal settings, reply check fails | unchanged, exit 1 | AC-04 |
| `deploy` | running, too busy to answer | equal settings | unchanged, exit 1 | AC-04 |
| `deploy` | service running but not listening | equal settings | restarted with reason | AC-05 |
| `deploy` | both services running, restart needed | equal settings, fails afterwards | earlier model back, or all stopped | AC-13, AC-17 |
| `deploy` | healthy | equal settings, a service process does not meet AC-49 | restarted with reason | AC-05, AC-49 |
| `deploy` | healthy | different settings | refused, `switch` command shown | AC-06 |
| `deploy` | stopped | equal settings | services started | AC-05 |
| `deploy` | stopped | equal settings, fails | stays stopped, saved settings unchanged | AC-15 |
| `deploy` | stopped | different settings | refused | AC-06 |
| `deploy` | only one service running | equal settings | restarted; one return attempt on failure | AC-05, AC-16 |
| `deploy` | only one service running, or running model differs from saved | different from the saved settings, even if equal to the running model | refused | AC-06 |
| `deploy` | healthy | another engine executable installed since | unchanged, exit 0 | AC-03 |
| `deploy` | healthy, restart needed | saved model or executable not intact | unchanged, exit 1 | AC-59 |
| `deploy` | leftover services | any settings | leftovers stopped, then first `deploy` | AC-41 |
| `deploy` | running model differs from saved | equals the saved settings | restarted with the saved settings, reason shown | AC-05 |
| `deploy` | open Gateway | equal settings | all stopped, exit 1 | AC-19 |
| `deploy` | open Gateway | different settings | refused, nothing stopped | AC-06, AC-19 |
| `switch`, `restart`, `verify` | leftover services only | any | exit 1, "no Deployment", names `risu stop` | AC-58 |
| `switch` | no Deployment | any | exit 1, "no Deployment", nothing changed | AC-58 |
| `switch` | healthy | another model, checks pass | new model on record | AC-07 |
| `switch` | healthy | llama.cpp to vLLM and back | new engine on record | AC-08 |
| `switch` | healthy | identical settings | as `deploy` with equal settings | AC-10 |
| `switch` | healthy | same file, other revision | old file untouched | AC-10, AC-12 |
| `switch` | healthy | fails after the old service stopped | earlier model back | AC-13 |
| `switch` | healthy | fails before the old service stops | unchanged | AC-11 |
| `switch` | stopped | same settings, saved model or executable not intact | model obtained again, installed executable used | AC-10 |
| `switch` | only one service running | fails before a service is stopped or started | unchanged | AC-11 |
| `switch` | a service running | saved model or executable not intact | refused, way forward shown | AC-11 |
| `switch` | stopped | checks pass | new model on record and running | AC-07 |
| `switch` | stopped | fails | stays stopped | AC-15 |
| `switch` | only one service running | fails after a service was stopped or started | saved model started once | AC-16 |
| `switch` | running model differs from saved | fails | returns to the saved model | AC-13 |
| `switch` | open Gateway | any | all stopped, no return | AC-19 |
| `restart` | no Deployment | any | exit 1, "no Deployment", nothing changed | AC-58 |
| `restart` | running or stopped | saved model or executable not intact | unchanged, exit 1, way forward named | AC-59 |
| `restart` | healthy, stopped, or only one service running | checks pass | saved model running, exit 0 | AC-59 |
| `restart` | any with saved settings | fails after a service was stopped or started | all stopped, settings and key kept | AC-20 |
| `restart` | any with saved settings | only the reply check fails | kept running, exit 1, warning | AC-20 |
| `restart` | running model differs from saved | checks pass | saved model running | AC-52, AC-59 |
| `restart` | open Gateway, before or afterwards | any | all stopped | AC-19 |
| `stop` | no Deployment, no leftovers | any | exit 1, "no Deployment" | AC-58 |
| `stop` | healthy, or engine gone | any | all stopped, records kept | AC-29 |
| `stop` | stopped | any | exit 0 | AC-29 |
| `stop` | leftover services | any | stopped, exit 0 | AC-32 |
| `stop` | any running | process ignores the request | ended by force with children | AC-30 |
| `status` | no Deployment | any | exit 1, "no Deployment" | AC-34 |
| `status` | every other state | any | one conclusion and, where AC-35 names one, the next command; exit 0 | AC-34, AC-35 |
| `status` | any | cannot be determined | exit 1 with the reason | AC-34 |
| `status` | any with an open Gateway | any other conclusion | open Gateway and `risu stop` named | AC-35 |
| `status` | after an operation ended, with or without a Deployment | each outcome; key replaced; no record | last operation, outcome, reason shown | AC-63 |
| `verify` | no Deployment | any | exit 1, "no Deployment" | AC-58 |
| `verify` | healthy | any | exit 0 | AC-37 |
| `verify` | stopped, engine gone, model differs, open Gateway | any | exit 1, failed check named, nothing changed | AC-37 |
| `verify` | saved settings | key file unusable | exit 1, names `risu restart` | AC-37 |
| `verify`, `key` | unfinished operation | saved settings exist | work against the saved settings | AC-27 |
| `key` | no saved settings | key file absent or present; `--engine` given or not | exit 1, "no Deployment" | AC-43 |
| any | unfinished operation | next change fails too | earlier state recorded by the unfinished operation | AC-27, AC-13, AC-15, AC-16 |
| any | unfinished operation | its services pass the checks against the saved settings | kept | AC-27 |
| any but `status`, `stop` | saved settings unreadable | any | exit 1, nothing changed | AC-68 |
| `status`, `stop` | saved settings unreadable | any | reported; services stopped | AC-68 |
| `key` | saved settings, any service state | key file usable | the key only, exit 0 | AC-43 |
| `key` | saved settings | key file unusable | exit 1, names `risu restart` | AC-45 |

## 2. Check × result

| Type | Field: check | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| success rule | all four | all pass | success, saved settings written | AC-01, AC-07 |
| process check | ports | held by RISU's own processes | pass | AC-01 |
| process check | ports | held by a foreign process | refuse, name it, send it no key | AC-39, AC-47 |
| process check | service process | missing, or not listening | fail | AC-05, AC-37 |
| model check | API model name | differs | fail | AC-05, AC-37 |
| model check, key check | answer | none within 30 seconds, services just started | fail | AC-13 |
| model check, key check | answer | none within 30 seconds, running services | left running, reported | AC-04, AC-34, AC-37 |
| model check | model path | differs, same API model name | fail | AC-05, AC-37 |
| model check | context; parallel slots (llama.cpp and vLLM) | started with other values | fail | AC-05, AC-37 |
| model check | loading | not finished within the limit | fail | AC-21 |
| key check | no key; wrong key; model list and chat | 401 | pass | AC-01 |
| key check | path outside the API, valid key | not 404 | fail | AC-05, AC-37 |
| key check | engine port, wrong key | not refused | fail | AC-05, AC-37 |
| key check | no key; wrong key | any other status | open Gateway | AC-19, AC-37 |
| key check | valid key | not 200 | fail | AC-05, AC-37 |
| reply check | reply | empty, only reasoning text, error, or over 300 seconds | fail | AC-04, AC-18, AC-37 |

## 3. Requested settings × saved settings

| Type | Field: option | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| `deploy` | any option but `--engine` | not given | counts as equal | AC-03 |
| `deploy` | `--engine` | not given | llama.cpp | AC-03 |
| `deploy` | model, name, context, revision; parallel (llama.cpp and vLLM) | given and different | refused, listed | AC-06 |
| `deploy` | engine | other engine of the same family | refused, listed | AC-06 |
| `deploy` | branch of the model repository | moved since | equal, nothing downloaded | AC-03 |
| `deploy` | context, name | different, same model | printed command names the saved commit, or the requested path if no commit is saved | AC-06 |
| `deploy` | any | different, saved model or executable not intact, service running | `risu stop` named before `risu switch` | AC-06 |
| `deploy` | engine | different, no model given | no command, explained | AC-06 |
| `deploy` | `--revision` | other text, saved requested revision or saved commit | same model | AC-03 |
| `deploy` | `--model-path` | same path, file replaced or link moved | different model, refused | AC-06 |
| `switch` | `--model-path` | same path, file replaced or link moved, service running | refused, `risu stop` first | AC-11 |
| `switch` | `--model-path` | same path, file replaced or link moved, stopped | loads the new file | AC-10, AC-07 |
| `restart` | saved local model | file replaced or link moved | not loaded, exit 1 | AC-59 |
| `deploy` | model source | the saved model named by the other source | different model, refused | AC-06 |
| `switch` | revision | another name for the saved commit | name saved, no restart | AC-09 |
| `switch` | `--engine` | not given | llama.cpp, as in v0.1.0 | AC-07 |
| any | `--revision` without `--repo` | given | rejected locally | AC-09 |
| `switch` | revision | not given, saved repository and file | saved requested revision | AC-09 |
| printed command | value | needs quoting; from the Remote Host with other characters | quoted; no command | AC-64 |
| `switch` | name, context, parallel | not given | saved value kept | AC-09 |
| `switch` | name | given | new name, stated on completion | AC-02, AC-07 |
| `switch` | revision | points to the saved commit | identical settings | AC-10 |
| `switch` | revision | points to another commit | a change | AC-10, AC-12 |
| first `deploy` | name | not given | `class-llm` | AC-02 |
| Basalt saved settings | model source | v0.1.0 record without source and commit | `deploy`: same repository and file count as the same model | AC-51 |
| Basalt saved settings | commit | v0.1.0 record without it | `switch`: counts as different | AC-10 |

## 4. Failure while returning to the earlier state

| Type | Field: what fails | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| return | process, model or key check | earlier services had been running | all stopped, both errors shown | AC-17 |
| return | reply check only | the other checks pass | kept running, warning | AC-18 |
| return | loading | over the limit | as a failed model check | AC-17, AC-21 |
| return | Gateway | open | all stopped | AC-19 |
| return | anything | second attempt | none | AC-17 |
| return | old or new process | still exists after being ended by force | no return, exit 1 | AC-30 |

## 5. Interruption × phase

"Ends" means the SSH session ends on the Remote Host: Ctrl+C, closed window or dropped connection.

| Type | Field: phase | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| `deploy`, `switch` | tool installation, download | session ends | work stops within 60 seconds, process ids unchanged | AC-22 |
| `deploy`, `switch` | stopping the old services | session ends | earlier state | AC-22 |
| `deploy`, `switch` | engine loading | session ends | earlier state | AC-22 |
| `deploy`, `switch` | Gateway start, checks | session ends | earlier state | AC-22 |
| `deploy`, `switch` | return in progress | session ends | return completes | AC-22 |
| `deploy`, `switch` | after all four checks passed | settings cannot be saved | counts as failed | AC-23 |
| `deploy`, `switch` | after all four checks passed | session ends | new Deployment stays | AC-23 |
| `deploy`, `switch` | any | network fails, Remote Host does not notice | new Deployment stays if the checks pass | AC-23 |
| `deploy`, `switch` | tool installation, download | same command again | completes, complete files not fetched again, partial model file continued | AC-28 |
| `prepare` | any | session ends | ends within 60 seconds, others no longer refused | AC-66 |
| `status`, `verify`, `key`, `preflight` | any | connection lost or Ctrl+C | exit 2, nothing changed | AC-25 |
| `restart` | any | session ends | restart runs to its end | AC-24 |
| `stop` | any | session ends | stop runs to its end | AC-60 |
| CLI | message | connection lost | exit 2, result unknown, `risu status` | AC-25 |
| CLI | message | Ctrl+C in `deploy`, `switch` | exit 2, incomplete change is undone, `risu status` | AC-26 |
| CLI | message | `prepare`: connection lost or Ctrl+C | exit 2, run `risu prepare` again | AC-25 |
| CLI | message | Ctrl+C in `restart`, `stop` | exit 2, continues on the Remote Host, `risu status` | AC-60 |
| operation | process | killed, or Remote Host restarted | reported, tidied by the next change | AC-27 |

## 6. Command × operation in progress

| Type | Field: running operation | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| `deploy`, `switch`, `restart`, `verify`, `key`, `prepare` | any operation or `prepare`, either family | any phase | exit 1, operation and start time named | AC-33 |
| any of these, and `stop` | v0.1.0 operation that holds its lock | any | refused | AC-33 |
| any change | `status`, `verify`, `key` | running | goes ahead | AC-33 |
| any two commands | uploaded scripts | overlapping, also of different versions | each runs its own | AC-65 |
| any of these | lock | Remote Host cannot enforce it | refuse, name what is missing | AC-33 |
| `preflight`, `tunnel` | any | any phase | work | AC-33 |
| `status` | any | any phase | works, no file of the Deployment changed | AC-34, AC-36 |
| `stop` | `deploy`, `switch`, `restart` | before the old service stops | all stopped, no later start | AC-31 |
| `stop` | `deploy`, `switch`, `restart` | loading, Gateway start, checks | all stopped, no later start | AC-31 |
| `stop` | return to the earlier state | any | all stopped, no later start | AC-31 |
| `stop` | first `deploy` | any | all stopped, no saved settings | AC-31 |
| `stop` | `deploy`, `switch`, `restart` | saved settings just written | all stopped, new settings stay | AC-31 |
| `stop` | `stop` | any | same end state, exit 0 | AC-31 |
| `stop` | `deploy`, `switch`, `restart` of the other engine family | any | not affected | AC-31 |
| interrupted operation | after `stop` exits 0 | any phase | ends within 60 seconds | AC-31 |
| `stop` | `prepare` | any | the Deployment's services stop, `prepare` goes on | AC-61 |

## 7. What else is on the Remote Host

| Type | Field | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| port | Gateway port, engine port | foreign process, before a change | refused, named, unchanged | AC-39 |
| port | either | foreign process, `verify` | exit 1, named | AC-39 |
| port | either | foreign process, `stop` | own services stopped | AC-39 |
| port | either | foreign process, `status` | named | AC-35 |
| refusals | several apply at once | any | fixed order | AC-67 |
| process | child of a service whose parent is gone | any | still a RISU process | AC-30, AC-32 |
| process | service | still exists after being ended by force | command exits 1, starts nothing | AC-30 |
| process record | process id | reused by another process | "not running", never signalled | AC-38 |
| other family | services | running | refused, `risu stop` command shown | AC-40 |
| other family | only it has a Deployment | `switch`, `restart`, `verify` with this family | "no Deployment", other family named | AC-58, AC-67 |
| other family | nothing | commands without `--engine` | act on the family that has a state | AC-62 |
| other family | services | stopped | proceeds; commands need `--engine` as in v0.1.0 | AC-62 |

## 8. API Key

| Type | Field | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| output | every command but `key` | success and failure | no API Key, no internal key | AC-42 |
| value | after each operation | key file holds a key | unchanged | AC-44 |
| key file | unusable | first `deploy` | new key | AC-45 |
| key file | unusable: missing, empty, malformed | `deploy` equal, `switch`, `restart` | new key, warning | AC-45 |
| key file | unusable | `switch` fails before the services stop | no new key saved | AC-45 |
| key file | unusable | `switch` fails later | earlier model with the new key | AC-45 |
| replacement | connection lost before the warning | `status` | says that the key was replaced | AC-63 |
| key file | unusable | `status` | reported | AC-35 |
| process arguments | any process | any time | no API Key, no internal key | AC-46 |
| recipient | port | process check for it not just made and passed | no key sent | AC-47 |
| route | proxy in environment or configuration file | loopback requests | direct | AC-48 |

## 9. Hugging Face token and remote text

| Type | Field | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| token | download step | `--repo` given | available | AC-49 |
| token | service processes, installation steps | any | absent | AC-49 |
| token | process arguments, output | any | absent | AC-49 |
| token | files on the Remote Host | any | absent | AC-49 |
| remote text | stdout, stderr | success, script failure, unreadable output, connection error | control characters removed as AC-50 states | AC-50 |
| remote text | single value inside a RISU line or command | newline, carriage return, tab, invisible formatting | removed too | AC-50 |

## 10. Upgrade, tests, release

| Type | Field | Boundary | Expected behaviour | AC |
|---|---|---|---|---|
| v0.1.0 Deployment | healthy | each command | works, key unchanged | AC-51 |
| v0.1.0 Deployment | saved settings do not match | `status`, `restart` | reported, repaired | AC-52 |
| automated tests | each Inference Engine | seven actions | covered through the CLI | AC-53 |
| coverage | child processes | CLI and core modules | counted | AC-54 |
| bundled scripts | hash | any third-party script changed | test fails | AC-55 |
| real host | each Inference Engine | before the tag | six actions pass | AC-56 |
| release | tag, README, messages, release note | v0.2.0 | consistent | AC-57 |
