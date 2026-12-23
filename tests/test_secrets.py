"""Key 與 Hugging Face token 只到得了該拿到它們的地方：真的 risu、sshd 與 Caddy，引擎是替身。"""

import hashlib
import re
import subprocess
import time
from pathlib import PurePosixPath

import pytest

from conftest import docker
from exec_record import recording_execs, snapshot
from probes import (
    ENGINE_PORT, GATEWAY_PORT, clear_behaviour, clock, events, files_holding, gateway_status, in_host,
    listening_ports, pids_named, set_behaviour,
)
from risu.transport import SshTransport
from risu_cli import risu, start_risu, ssh_options
from stand_ins import models


_CLASSIC_KEY_FILE = "/workspace/student-llm/secrets/api-key.txt"
_CLASSIC_GATEWAY_FILE = "/workspace/student-llm/caddy/Caddyfile"
_VLLM_KEY_FILE = "/workspace/student-llm/secrets/vllm-backend.key"
_RECORDER = "http://127.0.0.1:8098"
_PROXY_VARIABLES = {
    name: _RECORDER
    for name in ("http_proxy", "https_proxy", "all_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")
}
# proxy 讓一般的請求改走記錄器；connect-to 連「不用 proxy」的請求也帶走。
_CURLRC = f'proxy = "{_RECORDER}"\nconnect-to = "::127.0.0.1:8098"\n'
_RECORDER_LOG = "/opt/risu-test/log/recorder.jsonl"


def _divert_requests(machine, client_key) -> None:
    """啟動記錄器並寫好 ~/.curlrc；先做正向對照，再清空紀錄。"""
    name = machine.container
    in_host(name, "sh", "-c", "cat > /root/.curlrc", input=_CURLRC.encode())
    docker("exec", "-d", name, "python3", "/opt/risu-test/recorder.py")
    in_host(name, "timeout", "20", "sh", "-c", f"until [ -s {_RECORDER_LOG} ]; do sleep 0.1; done")
    transport = SshTransport(
        "127.0.0.1", port=machine.port, username="root",
        identity=client_key, known_hosts=machine.known_hosts,
    )
    # 依序：只靠環境變數、再加上 ~/.curlrc、不用 proxy 但仍被 connect-to 帶走。
    result = transport.run_script(
        "curl -q -sS -o /dev/null http://127.0.0.1:18081/environment\n"
        "curl -sS -o /dev/null http://127.0.0.1:18081/plain\n"
        "curl --noproxy '*' -sS -o /dev/null http://127.0.0.1:18081/diverted\n"
    )
    assert result.exit_status == 0, result.stderr
    lines = [event["line"] for event in events(name, "recorder") if event["event"] == "request"]
    assert lines == [
        "GET http://127.0.0.1:18081/environment HTTP/1.1",
        "CONNECT 127.0.0.1:8098 HTTP/1.1",
        "GET /diverted HTTP/1.1",
    ], lines
    in_host(name, "truncate", "-s", "0", _RECORDER_LOG)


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


def _readable_by_student(container: str, path: str) -> bool:
    command = ["docker", "exec", "-u", "student", container, "head", "-c", "1", path]
    result = subprocess.run(command, capture_output=True, timeout=60)
    assert result.returncode == 0 or b"Permission denied" in result.stderr, result.stderr
    return result.returncode == 0


def _check_key_files(container: str, keys: list[str], expected) -> list[str]:
    """含 Key 的檔案都只有 root 能讀寫；回傳它們的路徑。"""
    found = files_holding(container, keys)
    assert set(expected) <= set(found), found
    assert set(found.values()) == {(0o600, 0)}, found
    assert not [path for path in found if _readable_by_student(container, path)]
    return list(found)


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
    machine = new_host("--cap-add", "SYS_PTRACE", environment=_PROXY_VARIABLES)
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
        # 權限被放寬之後，restart 收回它。
        held = _check_key_files(name, keys, key_files)
        folders = sorted({str(PurePosixPath(path).parent) for path in held})
        in_host(name, "chmod", "644", *held)
        in_host(name, "chmod", "755", *folders)
        run("restart")
        _check_key_files(name, keys, key_files)
        assert in_host(name, "stat", "-c", "%a", *folders).split() == [b"700"] * len(folders), folders
        running = snapshot(name)
        run("stop")
        execs = recording.finish()

    assert all(keys) and len(set(keys)) == len(keys)
    processes = execs + during + running
    for service in services:
        assert _seen(running, *service), service
    for request in requests:
        assert _seen(processes, *request), request
    assert not _arguments_holding(processes, keys)

    # 對 loopback 的請求沒有一個經過記錄器；記錄器本身到最後都在。
    assert 8098 in listening_ports(name)
    assert not events(name, "recorder")


def test_a_failed_vllm_deployment_leaves_its_key_files_to_root_only(new_host, client_key):
    machine = new_host(environment={"RISU_LOAD_LIMIT_SECONDS": "6"})
    name, host = machine.container, ssh_options(machine, client_key)
    set_behaviour(name, "never-listen")

    code, out, err = risu(
        "deploy", *host, "--engine", "vllm", "--model-path", "/models/local-transformers"
    )

    assert code == 1, out + err
    keys = [in_host(name, "cat", path).decode().strip() for path in (_CLASSIC_KEY_FILE, _VLLM_KEY_FILE)]
    _check_key_files(name, keys, [_CLASSIC_KEY_FILE, _VLLM_KEY_FILE])
    assert not listening_ports(name) & {ENGINE_PORT, GATEWAY_PORT}


_TOKEN = "hf_madeup_operator"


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
    if engine != "basalt":
        return args[:-1] == _CLASSIC_HOLDERS[-1] and args[-1] in ("deploy", "switch")
    # uv 工具環境的位置由 uv 決定：只有直譯器與 hf 的路徑用樣式比對，而且要在同一個 bin 資料夾。
    if len(args) != 9 or not re.fullmatch(r"/.+/bin/python[0-9.]*", args[0]):
        return False
    return (
        args[1] == f"{PurePosixPath(args[0]).parent}/hf"
        and args[2:6] == ("download", "risu-test/basalt", "model.basalt", "--revision")
        and args[6] in ("main", models.OLDER)
        and args[7:] == ("--local-dir", "/workspace/basalt-llm/models/risu-test--basalt")
    )


def _may_hold_the_token(engine: str, args: tuple[str, ...]) -> bool:
    if _is_download(engine, args):
        return True
    wrappers = (
        [("bash", "/workspace/risu/deploy_basalt.sh")] if engine == "basalt" else _CLASSIC_HOLDERS[:-1]
    )
    return args[-1] in ("deploy", "switch") and args[:-1] in wrappers


def _holding(processes, token: str):
    return [p for p in processes if any(token in value for value in p.environment.values())]


def _times(processes, program: str, *parts: str) -> list[float]:
    return [p.time for p in processes if _seen([p], program, *parts)]


_CLASSIC_INSTALLS = [("python3", "-m", "venv"), ("hf-venv/bin/python", "-m", "pip", "install")]

# 引擎、倉庫、檔名、下載之前一定要看到的安裝與檢查、之後啟動的服務、下載站會收到的請求。
# Basalt 只下載單一檔案，不另外查 revision 指到哪個 commit。
_DOWNLOADS = [
    pytest.param(
        "llama.cpp", "risu-test/llama", "model.gguf",
        [*_CLASSIC_INSTALLS, ("engines/llama-server", "--help")],
        [("engines/llama-server", "--model"), ("caddy-2.11.9", "run")],
        {"look-up", "file"},
        id="llama.cpp",
    ),
    pytest.param(
        "vllm", "risu-test/vllm", None,
        [*_CLASSIC_INSTALLS, ("engines/vllm", "--help")],
        # 由下載模型的那個 manager.py 啟動，直譯器是 hf-venv 的。
        [("hf-venv/bin/python", "supervise-vllm"), ("engines/vllm", "serve"), ("caddy-2.11.9", "run")],
        {"look-up", "file"},
        id="vllm",
    ),
    pytest.param(
        "basalt", "risu-test/basalt", "model.basalt",
        [("uv", "sync"), ("engines/basalt", "doctor"), ("uv", "tool", "run")],
        [("engines/basalt", "serve"), ("caddy-2.11.9", "run")],
        {"file"},
        id="basalt",
    ),
]


@pytest.mark.parametrize("engine, repo, file, checks, services, kinds", _DOWNLOADS)
def test_the_token_reaches_only_the_download_step(
    new_host, client_key, engine, repo, file, checks, services, kinds
):
    machine = new_host("--cap-add", "SYS_PTRACE")
    name, host = machine.container, ssh_options(machine, client_key)
    set_behaviour(name, "private", _digest(_TOKEN))
    # 第一個請求之前還沒有紀錄檔。
    in_host(name, "touch", "/opt/risu-test/log/hub.jsonl")
    source = ["--engine", engine, "--repo", repo] + (["--file", file] if file else [])
    # Operator 貼上的 token 常帶行尾。
    env = {"HF_TOKEN": f"{_TOKEN}\r\n"}
    outputs = []

    def run(command: str, *options: str, env=None) -> None:
        code, out, err = risu(command, *host, *options, env=env)
        outputs.append(out + err)
        assert code == 0, out + err

    with recording_execs(machine, client_key) as recording:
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
        deployed = clock(name)
        run("switch", *source, "--revision", models.OLDER, env=env)
        run("restart")
        running = snapshot(name)
        run("stop")
        execs = recording.finish()

    processes = execs + during + running
    unexpected = {p.args for p in _holding(processes, _TOKEN) if not _may_hold_the_token(engine, p.args)}
    assert not unexpected, unexpected

    # 下載的程序拿到去掉行尾的值，名稱只有 HF_TOKEN。
    assert [p for p in during if _is_download(engine, p.args)], [p.args for p in during]
    for download in (p for p in processes if _is_download(engine, p.args)):
        assert download.environment.get("HF_TOKEN") == _TOKEN, download.args
        assert "HUGGING_FACE_HUB_TOKEN" not in download.environment, download.args

    # 安裝與檢查在下載站收到第一個請求之前，服務在最後一個請求之後。
    requests = [e for e in events(name, "hub") if since < e["time"] < deployed]
    for check in checks:
        assert min(_times(execs, *check), default=deployed) < requests[0]["time"], check
    for service in services:
        assert any(requests[-1]["time"] < at < deployed for at in _times(execs, *service)), service

    assert not _arguments_holding(processes, [_TOKEN])
    assert not [output for output in outputs if _TOKEN in output]
    assert not files_holding(name, [_TOKEN])
    downloads = events(name, "hub")
    assert all(e["token"] for e in downloads), downloads
    assert kinds <= {e["event"] for e in downloads}, downloads


_HOST_TOKEN, _HOST_HUB_TOKEN = "hf_madeup_host", "hf_madeup_hub"
_DROP_TOKENS = "unset HF_TOKEN HUGGING_FACE_HUB_TOKEN"
_BY_ENGINE = {case.values[0]: case.values[1:] for case in _DOWNLOADS}


def _started_before_risu_has_control(args: tuple[str, ...]) -> bool:
    """主機為 RISU 開的登入 shell、收腳本的 shell，以及一開始就收掉 token 的上傳指令。"""
    if args in (("bash", "-s"), ("bash", "-c", "bash -s")):
        return True
    return args[:2] == ("bash", "-c") and len(args) == 3 and args[2].startswith(_DROP_TOKENS)


# 引擎、Remote Host 自己的環境、Operator 給的 token、下載步驟應該拿到的那一個。
_HOST_TOKENS = [
    pytest.param("llama.cpp", {"HF_TOKEN": _HOST_TOKEN}, None, _HOST_TOKEN, id="HF_TOKEN"),
    pytest.param(
        "basalt", {"HUGGING_FACE_HUB_TOKEN": _HOST_HUB_TOKEN}, None, _HOST_HUB_TOKEN,
        id="HUGGING_FACE_HUB_TOKEN",
    ),
    pytest.param(
        "vllm", {"HF_TOKEN": _HOST_TOKEN, "HUGGING_FACE_HUB_TOKEN": _HOST_HUB_TOKEN}, _TOKEN, _TOKEN,
        id="both-and-the-operators",
    ),
]


@pytest.mark.parametrize("engine, host_environment, operator_token, winner", _HOST_TOKENS)
def test_the_hosts_own_token_reaches_only_the_download_step(
    new_host, client_key, engine, host_environment, operator_token, winner
):
    repo, file, checks, services, _ = _BY_ENGINE[engine]
    machine = new_host("--cap-add", "SYS_PTRACE", environment=host_environment)
    name, host = machine.container, ssh_options(machine, client_key)
    set_behaviour(name, "private", _digest(winner))
    source = ["--engine", engine, "--repo", repo] + (["--file", file] if file else [])
    env = {"HF_TOKEN": operator_token} if operator_token else None
    tokens = [*host_environment.values(), *([operator_token] if operator_token else [])]
    outputs = []

    def run(command: str, *options: str, env=None) -> None:
        code, out, err = risu(command, *host, *options, env=env)
        outputs.append(out + err)
        assert code == 0, out + err

    with recording_execs(machine, client_key) as recording:
        run("preflight", "--engine", engine)
        run("deploy", *source, env=env)
        running = snapshot(name)
        run("restart")
        run("key")
        if engine == "llama.cpp":
            # 容器裡沒有 vLLM 的套件，安裝不會成功；要看的是安裝步驟拿到什麼。
            outputs.append("".join(risu("prepare", *host, "--engine", "vllm")[1:]))
        if engine == "basalt":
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

    downloads = [p for p in execs if _is_download(engine, p.args)]
    assert downloads, [p.args for p in execs]
    for download in downloads:
        assert download.environment.get("HF_TOKEN") == winner, download.args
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


@pytest.mark.parametrize("engine", ["llama.cpp", "vllm", "basalt"])
def test_a_refused_token_is_not_shown(new_host, client_key, engine):
    repo, file, *_ = _BY_ENGINE[engine]
    machine = new_host()
    name, host = machine.container, ssh_options(machine, client_key)
    set_behaviour(name, "private", _digest("hf_madeup_another"))
    # 下載站把收到的 token 寫進它的錯誤訊息。
    set_behaviour(name, "repeat-token")
    source = ["--engine", engine, "--repo", repo] + (["--file", file] if file else [])
    # llama.cpp 這一例在健康的 Deployment 上 switch；另外兩例是首次部署。
    healthy = engine == "llama.cpp"
    if healthy:
        code, out, err = risu("deploy", *host, "--engine", engine, "--model-path", "/models/local.gguf")
        assert code == 0, out + err
        key = risu("key", *host)[1].strip()
        engine_pids = pids_named(name, "llama-server")

    code, out, err = risu("switch" if healthy else "deploy", *host, *source, env={"HF_TOKEN": _TOKEN})

    assert code == 1, out + err
    assert "Received token: [REDACTED]" in out + err, out + err
    assert _TOKEN not in out + err
    assert not files_holding(name, [_TOKEN])
    if healthy:
        assert gateway_status(name, "/v1/models", key) == "200"
        assert engine_pids and pids_named(name, "llama-server") == engine_pids
    else:
        assert not listening_ports(name) & {ENGINE_PORT, GATEWAY_PORT}


_EARLIER_TOKEN = "hf_madeup_earlier"


@pytest.mark.parametrize("engine", ["llama.cpp", "vllm", "basalt"])
def test_a_v010_deployment_keeps_working_and_its_services_have_no_token(
    new_host, client_key, v010_deployment, engine
):
    repo, file, *_ = _BY_ENGINE[engine]
    machine = new_host("--cap-add", "SYS_PTRACE")
    name, host = machine.container, ssh_options(machine, client_key)
    v010_deployment(machine, engine, {"HF_TOKEN": _EARLIER_TOKEN})
    app = "basalt-llm" if engine == "basalt" else "student-llm"
    key_file = f"/workspace/{app}/secrets/api-key.txt"
    key = in_host(name, "cat", key_file).decode().strip()
    source = ["--engine", engine, "--repo", repo] + (["--file", file] if file else [])
    tokens = [_TOKEN, _EARLIER_TOKEN]

    def run(command: str, *options: str, env=None) -> str:
        code, out, err = risu(command, *host, *options, env=env)
        assert code == 0, out + err
        return out

    def services_without_tokens():
        running = snapshot(name)
        assert _seen(running, "caddy-2.11.9", "run")
        for token in tokens:
            assert not {p.args for p in _holding(running, token)}
        return running

    with recording_execs(machine, client_key) as recording:
        run("status")
        run("verify")
        engine_pids = pids_named(name, "basalt")
        run("deploy", *source, env={"HF_TOKEN": _TOKEN})
        deployed = services_without_tokens()
        if engine == "basalt":
            assert engine_pids and set(pids_named(name, "basalt")).isdisjoint(engine_pids)
        run("restart")
        restarted = services_without_tokens()
        run("verify")
        assert run("key").strip() == key
        run("stop")
        execs = recording.finish()

    unexpected = {p.args for p in _holding(execs, _TOKEN) if not _may_hold_the_token(engine, p.args)}
    assert not unexpected, unexpected
    assert not {p.args for p in _holding(execs, _EARLIER_TOKEN)}
    keys = [key]
    if engine == "vllm":
        keys.append(in_host(name, "cat", _VLLM_KEY_FILE).decode().strip())
    assert not _arguments_holding(execs + deployed + restarted, keys)
    assert not listening_ports(name) & {ENGINE_PORT, GATEWAY_PORT}
