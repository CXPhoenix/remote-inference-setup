"""Key 與 Hugging Face token 只到得了該拿到它們的地方：真的 risu、sshd 與 Caddy，引擎是替身。"""

import hashlib
import time
from pathlib import PurePosixPath

import pytest

from exec_record import recording_execs, snapshot
from probes import (
    ENGINE_PORT, GATEWAY_PORT, clear_behaviour, clock, events, files_holding, in_host, listening_ports,
    set_behaviour,
)
from risu.transport import SshTransport
from risu_cli import risu, start_risu, ssh_options
from stand_ins import models


_CLASSIC_KEY_FILE = "/workspace/student-llm/secrets/api-key.txt"
_CLASSIC_GATEWAY_FILE = "/workspace/student-llm/caddy/Caddyfile"
_VLLM_KEY_FILE = "/workspace/student-llm/secrets/vllm-backend.key"
# 沒有人聽的 port：走 proxy 或被 connect-to 帶走的請求都會失敗。
_NOWHERE = "127.0.0.1:9"
_PROXY_VARIABLES = {
    name: f"http://{_NOWHERE}"
    for name in ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")
}
_CURLRC = f'proxy = "http://{_NOWHERE}"\nconnect-to = "::{_NOWHERE}"\n'


def _divert_requests(machine, client_key) -> None:
    """寫好 ~/.curlrc，並確認只有直連的請求到得了 loopback（用執行中的下載站）。"""
    in_host(machine.container, "sh", "-c", "cat > /root/.curlrc", input=_CURLRC.encode())
    transport = SshTransport(
        "127.0.0.1", port=machine.port, username="root",
        identity=client_key, known_hosts=machine.known_hosts,
    )
    # 依序：直連、只靠環境變數、不用 proxy 但讀 ~/.curlrc。
    result = transport.run_script(
        "url=http://127.0.0.1:8099/\n"
        "curl -q --noproxy '*' -s -o /dev/null $url; echo $?\n"
        "curl -q -s -o /dev/null $url; echo $?\n"
        "curl --noproxy '*' -s -o /dev/null $url; echo $?\n"
    )
    assert result.stdout == "0\n7\n7\n", result.stdout


def _wait_for_chat(container: str, stand_in: str, since: float) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if any(e["event"] == "chat" and e["time"] > since for e in events(container, stand_in)):
            return
        time.sleep(0.2)
    raise AssertionError("驗證請求沒有到達引擎")


def _wait_for_download(container: str, since: float, command) -> None:
    """等到下載站收到取檔案內容的請求。"""
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        asked = [
            e for e in events(container, "hub")
            if e["event"] == "file" and e["method"] == "GET" and e["time"] > since
        ]
        if asked:
            return
        assert command.process.poll() is None, command.output()
        time.sleep(0.2)
    raise AssertionError("下載的請求沒有到達下載站")


def _verify_with_a_held_reply(container: str, stand_in: str, host: list[str]):
    """在引擎扣住回覆時看一次所有程序，回傳那一刻的快照。"""
    set_behaviour(container, "reply-delay", "5")
    since = clock(container)
    verify = start_risu("verify", *host)
    try:
        _wait_for_chat(container, stand_in, since)
        during = snapshot(container)
        clear_behaviour(container, "reply-delay")
        code, out, err = verify.wait()
    finally:
        verify.kill()
    assert code == 0, out + err
    return during


def _check_key_files(container: str, keys: list[str], expected) -> None:
    """含 Key 的檔案都只有 root 能讀寫。"""
    found = files_holding(container, keys)
    assert set(expected) <= set(found), found
    assert set(found.values()) == {("600", "0")}, found


def _pieces(secret: str, length: int = 16) -> list[str]:
    """秘密的每一段連續 length 個字元。"""
    return [secret[at : at + length] for at in range(len(secret) - length + 1)]


def _arguments_holding(processes, secrets) -> list[tuple[str, int]]:
    """任何一個參數含有秘密的程序：只回報程式名稱與參數位置，不帶出秘密。"""
    return [
        (PurePosixPath(process.args[0]).name, position)
        for process in processes
        for position, argument in enumerate(process.args)
        if any(secret in argument for secret in secrets)
    ]


def _seen(processes, program: str, *parts: str) -> bool:
    """有沒有一個程序的第一個參數以 program 結尾，而且每個 part 都出現在某個參數裡。"""
    return any(
        process.args[0].endswith(program)
        and all(any(part in argument for argument in process.args) for part in parts)
        for process in processes
    )


def _engine_processes(services):
    """services 裡引擎本身的程序。"""
    return [service for service in services if service[0].startswith("engines/")]


# 引擎、事件紀錄的名稱、主機上的本機模型，以及一定要看到的程序。
_ENGINES = [
    pytest.param(
        "llama.cpp", "llama-server", "/models/local.gguf",
        [("engines/llama-server", "--model"), ("caddy-2.11.9", "run")],
        [],
        [_CLASSIC_KEY_FILE, _CLASSIC_GATEWAY_FILE],
        id="llama.cpp",
    ),
    pytest.param(
        "vllm", "vllm", "/models/local-transformers",
        # supervisor 與它啟動的 vllm serve 是兩個程序。
        [("python3", "supervise-vllm"), ("engines/vllm", "serve"), ("caddy-2.11.9", "run")],
        [],
        [_CLASSIC_KEY_FILE, _CLASSIC_GATEWAY_FILE, _VLLM_KEY_FILE],
        id="vllm",
    ),
    pytest.param(
        "basalt", "basalt", "/models/local.basalt",
        [("engines/basalt", "serve"), ("caddy-2.11.9", "run")],
        [("curl", "/v1/chat/completions")],
        ["/workspace/basalt-llm/secrets/api-key.txt", "/workspace/basalt-llm/caddy/Caddyfile"],
        id="basalt",
    ),
]


@pytest.mark.parametrize("engine, stand_in, model_path, services, requests, key_files", _ENGINES)
def test_keys_reach_only_their_recipients(
    new_host, client_key, engine, stand_in, model_path, services, requests, key_files
):
    machine = new_host(
        "--cap-add", "SYS_PTRACE", environment={**_PROXY_VARIABLES, "RISU_LOAD_LIMIT_SECONDS": "20"}
    )
    name, host = machine.container, ssh_options(machine, client_key)
    model = ["--engine", engine, "--model-path", model_path]
    _divert_requests(machine, client_key)

    def run(command: str, *options: str) -> str:
        code, out, err = risu(command, *host, *options)
        assert code == 0, out + err
        return out

    with recording_execs(machine, client_key) as recording:
        run("deploy", *model)
        run("preflight", "--engine", engine)
        during = _verify_with_a_held_reply(name, stand_in, host)
        run("status")
        key = run("key").strip()
        keys = [key]
        if engine == "vllm":
            keys.append(in_host(name, "cat", _VLLM_KEY_FILE).decode().strip())
        run("switch", *model, "--name", "other-name")
        run("restart")
        _check_key_files(name, keys, key_files)
        running = snapshot(name)
        # Key 檔開頭多了空行：驗證成不成功都不印出 Key，連一段也沒有（訊息可能折行）。
        in_host(name, "sed", "-i", "1s/^/\\n/", key_files[0])
        assert in_host(name, "cat", key_files[0]).startswith(f"\n{key}".encode())
        code, out, err = risu("verify", *host)
        assert not [part for part in _pieces(key) if part in out + err], code
        run("stop")
        execs = recording.finish()

    assert all(keys) and len(set(keys)) == len(keys)
    processes = execs + during + running
    for service in services:
        assert _seen(running, *service), service
    # 回覆被扣住時的快照看得到引擎，以及正在送驗證請求的程序。
    for seen in (*_engine_processes(services), *requests):
        assert _seen(during, *seen), seen
    assert not _arguments_holding(processes, keys)


_TOKEN = "hf_madeup_operator"
# 中間有空白的在送出請求之前就拒絕；另一個由下載站拒絕。
_BLANK_INSIDE, _UNKNOWN = "hf_madeup another", "hf_madeup_unknown"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# 可以有 token 的程序：RISU 自己把它交給下載步驟的腳本，以及下載的程序。完整的參數與動作都要相符。
_CLASSIC_HOLDERS = [
    ("bash", "/workspace/risu/deploy_student_llama.sh"),
    ("/usr/bin/env", "bash", "/workspace/student-llm/service.sh"),
    ("bash", "/workspace/student-llm/service.sh"),
    ("/workspace/student-llm/hf-venv/bin/python", "/workspace/student-llm/manager.py"),
]


def _is_download(engine: str, args: tuple[str, ...]) -> bool:
    if len(args) < 3:
        return False
    if engine != "basalt":
        return args[:-1] == _CLASSIC_HOLDERS[-1] and args[-1] in ("deploy", "switch")
    return args[0].rpartition("/")[2].startswith("python") and args[1].endswith("/hf") and args[2] == "download"


def _may_hold_the_token(engine: str, args: tuple[str, ...]) -> bool:
    if _is_download(engine, args):
        return True
    wrappers = (
        [("bash", "/workspace/risu/deploy_basalt.sh")] if engine == "basalt" else _CLASSIC_HOLDERS[:-1]
    )
    return args[-1] in ("deploy", "switch") and args[:-1] in wrappers


def _holding(processes, token: str):
    return [p for p in processes if any(token in value for value in p.environment.values())]


_CLASSIC_INSTALLS = [("python3", "-m", "venv"), ("hf-venv/bin/python", "-m", "pip", "install")]

# 引擎、倉庫、檔名，以及一定要看到的安裝與檢查步驟和服務。
_DOWNLOADS = [
    pytest.param(
        "llama.cpp", "risu-test/llama", "model.gguf",
        [*_CLASSIC_INSTALLS, ("engines/llama-server", "--help")],
        [("engines/llama-server", "--model"), ("caddy-2.11.9", "run")],
        id="llama.cpp",
    ),
    pytest.param(
        "vllm", "risu-test/vllm", None,
        [*_CLASSIC_INSTALLS, ("engines/vllm", "--help")],
        [("python3", "supervise-vllm"), ("engines/vllm", "serve"), ("caddy-2.11.9", "run")],
        id="vllm",
    ),
    pytest.param(
        "basalt", "risu-test/basalt", "model.basalt",
        [("uv", "sync"), ("engines/basalt", "doctor"), ("uv", "tool", "run")],
        [("engines/basalt", "serve"), ("caddy-2.11.9", "run")],
        id="basalt",
    ),
]


@pytest.mark.parametrize("engine, repo, file, checks, services", _DOWNLOADS)
def test_the_token_reaches_only_the_download_step(
    new_host, client_key, engine, repo, file, checks, services
):
    machine = new_host("--cap-add", "SYS_PTRACE")
    name, host = machine.container, ssh_options(machine, client_key)
    set_behaviour(name, "private", _digest(_TOKEN))
    # 下載站在它的回應裡帶上收到的 token。
    set_behaviour(name, "repeat-token")
    source = ["--engine", engine, "--repo", repo] + (["--file", file] if file else [])
    # Operator 貼上的 token 常帶換行，夾在中間或在結尾。
    env = {"HF_TOKEN": "hf_madeup_\r\noperator\r\n"}
    outputs = []

    def run(command: str, *options: str, env=None, expected: int = 0) -> str:
        code, out, err = risu(command, *host, *options, env=env)
        outputs.append(out + err)
        assert code == expected, out + err
        return out + err

    with recording_execs(machine, client_key) as recording:
        for token, message in (
            (_BLANK_INSIDE, "Hugging Face token 含有空白或控制字元，請重新設定。"),
            (_UNKNOWN, "Received token: [REDACTED]"),
        ):
            assert message in run("deploy", *source, env={"HF_TOKEN": token}, expected=1)
        since = clock(name)
        set_behaviour(name, "download-delay", "5")
        deploy = start_risu("deploy", *host, *source, env=env)
        try:
            _wait_for_download(name, since, deploy)
            during = snapshot(name)
            clear_behaviour(name, "download-delay")
            code, out, err = deploy.wait()
        finally:
            deploy.kill()
        outputs.append(out + err)
        assert code == 0, out + err
        assert "Received token: [REDACTED]" in out + err, out + err
        run("switch", *source, "--revision", models.OLDER, env=env)
        run("restart")
        running = snapshot(name)
        run("stop")
        execs = recording.finish()

    processes = execs + during + running
    tokens = [_TOKEN, _BLANK_INSIDE, _UNKNOWN]
    unexpected = {
        p.args for token in tokens for p in _holding(processes, token) if not _may_hold_the_token(engine, p.args)
    }
    assert not unexpected, unexpected

    # 下載的程序拿到去掉換行的值，名稱只有 HF_TOKEN。
    downloads = [p for p in during if _is_download(engine, p.args)]
    assert downloads, [p.args for p in during]
    for download in downloads:
        assert download.environment.get("HF_TOKEN") == _TOKEN, download.args
        assert "HUGGING_FACE_HUB_TOKEN" not in download.environment, download.args

    for step in checks:
        assert _seen(execs, *step), step
    for service in services:
        assert _seen(running, *service), service
    assert not _arguments_holding(processes, tokens)
    assert not [output for output in outputs if any(token in output for token in tokens)]
    assert not files_holding(name, tokens)


_HOST_TOKEN, _HOST_HUB_TOKEN = "hf_madeup_host", "hf_madeup_hub"
_DROP_TOKENS = "unset HF_TOKEN HUGGING_FACE_HUB_TOKEN"
_BY_ENGINE = {case.values[0]: case.values[1:] for case in _DOWNLOADS}


def _started_before_risu_has_control(args: tuple[str, ...]) -> bool:
    """主機為 RISU 開的登入 shell、收腳本的 shell，以及一開始就收掉 token 的上傳指令。"""
    if args in (("bash", "-s"), ("bash", "-c", "bash -s")):
        return True
    return args[:2] == ("bash", "-c") and len(args) == 3 and args[2].startswith(_DROP_TOKENS)


_ONLY_HUB = {"HUGGING_FACE_HUB_TOKEN": _HOST_HUB_TOKEN}
_BOTH = {"HF_TOKEN": _HOST_TOKEN, **_ONLY_HUB}

# 依序的每一段：Remote Host 自己的 token、指令、模型、Operator 給的 token、下載步驟應該拿到的那一個。
# 模型 local 是主機上的檔案，不下載；repo 是私人倉庫，older 是它的舊版。
_HOST_TOKENS = [
    pytest.param(
        "llama.cpp",
        [
            (_BOTH, "deploy", "local", None, None),
            (_BOTH, "switch", "repo", None, _HOST_TOKEN),
            (_ONLY_HUB, "switch", "older", None, _HOST_HUB_TOKEN),
        ],
        id="llama.cpp",
    ),
    pytest.param(
        "basalt",
        [
            (_BOTH, "deploy", "repo", _TOKEN, _TOKEN),
            (_ONLY_HUB, "switch", "older", None, _HOST_HUB_TOKEN),
        ],
        id="basalt",
    ),
]


def _set_host_tokens(container: str, variables: dict[str, str]) -> None:
    """換掉 /etc/environment 裡的 token 那幾行，其他行保留；秘密由 stdin 傳入。"""
    script = "sed -i '/^HF_TOKEN=/d;/^HUGGING_FACE_HUB_TOKEN=/d' /etc/environment && cat >> /etc/environment"
    lines = "".join(f"{key}={value}\n" for key, value in variables.items())
    in_host(container, "sh", "-c", script, input=lines.encode())


@pytest.mark.parametrize("engine, phases", _HOST_TOKENS)
def test_the_hosts_own_token_reaches_only_the_download_step(new_host, client_key, engine, phases):
    repo, file, checks, services = _BY_ENGINE[engine]
    # 主機匯出過和腳本變數同名的變數，token 的去向也不變。
    machine = new_host("--cap-add", "SYS_PTRACE", environment={**phases[0][0], "HUB_TOKEN": "unrelated"})
    name, host = machine.container, ssh_options(machine, client_key)
    source = ["--engine", engine, "--repo", repo] + (["--file", file] if file else [])
    options = {
        "local": ["--engine", engine, "--model-path", "/models/local.gguf"],
        "repo": source,
        "older": [*source, "--revision", models.OLDER],
    }
    tokens = list({
        token
        for host_tokens, _, _, operator_token, _ in phases
        for token in (*host_tokens.values(), operator_token)
        if token
    })
    outputs = []

    def run(command: str, *options: str, env=None) -> None:
        code, out, err = risu(command, *host, *options, env=env)
        outputs.append(out + err)
        assert code == 0, out + err

    with recording_execs(machine, client_key) as recording:
        run("preflight", "--engine", engine)
        # 每一段開始的時間，最後一個是全部結束的時間。
        marks = []
        for number, (host_tokens, command, model, operator_token, winner) in enumerate(phases):
            if number:
                _set_host_tokens(name, host_tokens)
            if winner:
                set_behaviour(name, "private", _digest(winner))
            marks.append(clock(name))
            run(command, *options[model], env={"HF_TOKEN": operator_token} if operator_token else None)
            if not number:
                running = snapshot(name)
        marks.append(clock(name))
        run("restart")
        run("key")
        if engine == "llama.cpp":
            # 容器裡沒有 vLLM 的套件，安裝不會成功；要看的是安裝步驟拿到什麼。
            outputs.append("".join(risu("prepare", *host, "--engine", "vllm")[1:]))
        run("stop")
        execs = recording.finish()

    processes = execs + running
    unexpected = {
        p.args
        for token in tokens
        for p in _holding(processes, token)
        if not _may_hold_the_token(engine, p.args) and not _started_before_risu_has_control(p.args)
    }
    assert not unexpected, unexpected

    for (_, command, model, _, winner), begun, ended in zip(phases, marks, marks[1:]):
        during = [p for p in execs if begun < p.time < ended]
        downloads = [p for p in during if _is_download(engine, p.args)]
        if winner is None:
            # 沒有東西要下載：RISU 啟動的程序都沒有 token。
            assert during and not downloads, [p.args for p in downloads]
            held = {p.args for token in tokens for p in _holding(during, token)}
            assert held and all(map(_started_before_risu_has_control, held)), held
            continue
        assert downloads, (command, model, [p.args for p in during])
        for download in downloads:
            assert download.environment.get("HF_TOKEN") == winner, (command, model, download.args)
            assert "HUGGING_FACE_HUB_TOKEN" not in download.environment, download.args

    for check in checks:
        assert _seen(execs, *check), check
    for service in services:
        assert _seen(running, *service), service
    assert _seen(execs, "bash", _DROP_TOKENS), "沒有看到上傳指令"
    if engine == "llama.cpp":
        assert _seen(execs, "uv", "pip", "install", "vllm=="), [p.args for p in execs]

    assert not _arguments_holding(processes, tokens)
    assert not [output for output in outputs if any(token in output for token in tokens)]
    # /etc/environment 是主機原本就放 token 的地方。
    assert set(files_holding(name, tokens)) == {"/etc/environment"}


_EARLIER_TOKEN = "hf_madeup_earlier"


@pytest.mark.parametrize("engine", ["llama.cpp", "vllm", "basalt"])
def test_a_v010_deployment_keeps_working_and_its_services_have_no_token(
    new_host, client_key, v010_deployment, engine
):
    repo, file, _, services = _BY_ENGINE[engine]
    machine = new_host()
    name, host = machine.container, ssh_options(machine, client_key)
    v010_deployment(machine, engine, {"HF_TOKEN": _EARLIER_TOKEN})
    app = "basalt-llm" if engine == "basalt" else "student-llm"
    key_file = f"/workspace/{app}/secrets/api-key.txt"
    key = in_host(name, "cat", key_file).decode().strip()
    source = ["--engine", engine, "--repo", repo] + (["--file", file] if file else [])

    def run(command: str, *options: str, env=None) -> str:
        code, out, err = risu(command, *host, *options, env=env)
        assert code == 0, out + err
        return out

    def services_without_tokens() -> None:
        running = snapshot(name)
        for service in (*_engine_processes(services), ("caddy-2.11.9", "run")):
            assert _seen(running, *service), service
        for token in (_TOKEN, _EARLIER_TOKEN):
            assert not {p.args for p in _holding(running, token)}

    run("status")
    run("verify")
    run("deploy", *source, env={"HF_TOKEN": _TOKEN})
    services_without_tokens()
    run("restart")
    services_without_tokens()
    run("verify")
    assert run("key").strip() == key
    run("stop")
    assert not listening_ports(name) & {ENGINE_PORT, GATEWAY_PORT}
