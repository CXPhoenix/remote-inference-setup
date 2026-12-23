"""risu key 印出 Key 本身，不然就說明原因；狀態檔與 Key 檔由測試直接寫進容器。"""

import os
import shlex
import subprocess
import time

import pytest

from probes import (
    GATEWAY_PORT, engine_status, events, gateway_status, in_host, listening_ports, pids_named, set_behaviour,
    shows_no_key,
)
from risu_cli import command_words, risu, ssh_options

_DEPLOYMENTS = {
    "llama.cpp": ("/workspace/student-llm/config.json", "/workspace/student-llm/secrets/api-key.txt"),
    "basalt": ("/workspace/basalt-llm/risu.env", "/workspace/basalt-llm/secrets/api-key.txt"),
}

_KEY = "sk-risu-7Hq2mVx9RtB4nLc8JdW3pZs6YfK1aQe5"
# (說明, Key 檔的內容, risu key 印出的值)
_USABLE = [
    ("沒有結尾換行", _KEY.encode(), _KEY),
    ("結尾換行", f"{_KEY}\n".encode(), _KEY),
    ("CRLF", f"{_KEY}\r\n".encode(), _KEY),
    ("前後的空白與空行", f"\r\n \t\n  {_KEY} \t\r\n\n".encode(), _KEY),
    ("超過 64 KiB 的空白", b" " * 200_000 + _KEY.encode() + b"\r\n" * 100_000, _KEY),
    ("一個字元", b"k\n", "k"),
    ("不是 sk- 開頭", b"Class_room-2026\n", "Class_room-2026"),
]


# 內容都含 _KEY（或它的一部分），才看得出訊息有沒有帶出內容。
_UNUSABLE_CONTENTS = [
    ("空檔", b""),
    ("只有空白", b" \t\r\n\n"),
    ("兩行", f"{_KEY}\n{_KEY}\n".encode()),
    ("中間有空白", f"{_KEY[:20]} {_KEY[20:]}\n".encode()),
    ("其他字元", f"{_KEY}.old\n".encode()),
    ("NUL", _KEY.encode() + b"\x00\n"),
    ("BOM", b"\xef\xbb\xbf" + _KEY.encode() + b"\n"),
    ("form feed", f"\x0c{_KEY}\x0c\n".encode()),
    ("U+3000", f"\u3000{_KEY}\u3000\n".encode()),
    ("不是 UTF-8", _KEY.encode() + b"\xff\n"),
    ("超過 64 KiB", _KEY.encode() * 2_000),
    # 大到讀取指令在超過上限後就被中斷；這仍是內容不能用，不是讀取失敗。
    ("遠超過 64 KiB", _KEY.encode() * 100_000),
]
# (說明, 建立它的指令)；$1 是 Key 檔的路徑。
_UNUSABLE_OTHERS = [
    ("不存在", "true"),
    ("資料夾", 'mkdir "$1"'),
    ("FIFO", 'mkfifo "$1"'),
    ("指向不存在的 link", 'ln -s /nonexistent/api-key.txt "$1"'),
]


def _put(machine, path: str, make: str) -> None:
    """移除原本的東西，再以指令在同一個位置建立別的。"""
    in_host(machine.container, "sh", "-c", f'mkdir -p "$(dirname "$1")" && rm -rf -- "$1" && {make}', "sh", path)


def _write(machine, path: str, content: bytes) -> None:
    script = 'mkdir -p "$(dirname "$1")" && rm -rf -- "$1" && cat > "$1"'
    in_host(machine.container, "sh", "-c", script, "sh", path, input=content)


@pytest.mark.parametrize("engine", _DEPLOYMENTS)
def test_key_prints_the_trimmed_key_and_nothing_else(fresh_host_b, client_key, engine):
    state_file, key_file = _DEPLOYMENTS[engine]
    _write(fresh_host_b, state_file, b"saved\n")

    for case, content, key in _USABLE:
        _write(fresh_host_b, key_file, content)
        for chosen in ((), ("--engine", engine)):
            code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), *chosen)

            assert (code, out) == (0, key + os.linesep), (case, chosen, err)


@pytest.mark.parametrize("engine", _DEPLOYMENTS)
def test_key_refuses_an_unusable_key_file_and_names_restart(fresh_host_b, client_key, engine):
    state_file, key_file = _DEPLOYMENTS[engine]
    _write(fresh_host_b, state_file, b"saved\n")
    cases = [(case, lambda content=content: _write(fresh_host_b, key_file, content)) for case, content in _UNUSABLE_CONTENTS]
    cases += [(case, lambda make=make: _put(fresh_host_b, key_file, make)) for case, make in _UNUSABLE_OTHERS]

    for case, prepare in cases:
        prepare()
        for chosen in ((), ("--engine", engine)):
            code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), *chosen)

            assert (code, out) == (1, ""), (case, chosen, err)
            assert key_file in err and shows_no_key(err, _KEY), (case, chosen, err)
            hints = [shlex.split(line.removeprefix("執行：")) for line in err.splitlines() if line.startswith("執行：")]
            expected = ["risu", *command_words(fresh_host_b, client_key, "restart", *chosen)]
            assert hints == [expected], (case, err)


@pytest.mark.parametrize("engine", _DEPLOYMENTS)
def test_key_reports_a_key_file_that_cannot_be_read(fresh_host_b, client_key, engine):
    state_file, key_file = _DEPLOYMENTS[engine]
    _write(fresh_host_b, state_file, b"saved\n")
    # 一般檔案，但讀它連 root 都會失敗。
    _put(fresh_host_b, key_file, 'ln -s /proc/self/mem "$1"')

    for chosen in ((), ("--engine", engine)):
        code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), *chosen)

        assert (code, out) == (1, ""), (chosen, err)
        assert f"讀不到 API Key 檔：{key_file}" in err, (chosen, err)


@pytest.mark.parametrize("engine", _DEPLOYMENTS)
def test_key_without_saved_settings_reports_no_deployment(fresh_host_b, client_key, engine):
    state_file, key_file = _DEPLOYMENTS[engine]
    # 只有另一個家族部署過。
    (other_state, other_key), = (paths for name, paths in _DEPLOYMENTS.items() if name != engine)
    _write(fresh_host_b, other_state, b"saved\n")
    _write(fresh_host_b, other_key, f"{_KEY}\n".encode())

    for present in (False, True):
        if present:
            _write(fresh_host_b, key_file, f"{_KEY}\n".encode())
        code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), "--engine", engine)

        assert (code, out) == (1, ""), (present, err)
        assert "尚未完成首次部署" in err and shows_no_key(err, _KEY), (present, err)

    _put(fresh_host_b, other_state, "true")
    for present in (True, False):
        if not present:
            _put(fresh_host_b, key_file, "true")
            _put(fresh_host_b, other_key, "true")
        code, out, err = risu("key", *ssh_options(fresh_host_b, client_key))

        assert (code, out) == (1, ""), (present, err)
        assert "尚未完成首次部署" in err and shows_no_key(err, _KEY), (present, err)


@pytest.mark.parametrize("engine", _DEPLOYMENTS)
def test_key_stays_alone_on_stdout_when_the_login_shell_prints_text(fresh_host_b, client_key, engine):
    state_file, key_file = _DEPLOYMENTS[engine]
    _write(fresh_host_b, state_file, b"saved\n")
    _write(fresh_host_b, key_file, f"{_KEY}\n".encode())

    for greeting in ("printf 'Welcome to the GPU box\\n'\n", "printf 'Welcome to the GPU box'\n"):
        _write(fresh_host_b, "/root/.bashrc", greeting.encode())
        for chosen in ((), ("--engine", engine)):
            code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), *chosen)

            assert (code, out) == (0, _KEY + os.linesep), (greeting, chosen, err)


@pytest.mark.parametrize("status", [0, 3])
def test_key_reports_an_answer_that_cannot_be_read(fresh_host_b, client_key, status):
    # login shell 印完自己的文字就結束，RISU 的指令沒有執行。
    _write(fresh_host_b, "/root/.bashrc", f"printf 'Welcome {_KEY}\\n'; exit {status}\n".encode())

    code, out, err = risu("key", *ssh_options(fresh_host_b, client_key))

    assert (code, out) == (2, ""), err
    assert "輸出格式錯誤" in err and shows_no_key(err, _KEY), err


def test_key_that_fails_leaves_stdout_empty_when_the_login_shell_prints_text(fresh_host_b, client_key):
    _write(fresh_host_b, "/root/.bashrc", b"printf 'Welcome to the GPU box\\n'\n")

    code, out, err = risu("key", *ssh_options(fresh_host_b, client_key))

    assert (code, out) == (1, ""), err
    assert "尚未完成首次部署" in err


# ---------- 服務與 risu key 用同一個值 ----------

_SERVED = {
    "llama.cpp": ("/workspace/student-llm", "local.gguf"),
    "vllm": ("/workspace/student-llm", "local-transformers"),
    "basalt": ("/workspace/basalt-llm", "local.basalt"),
}
# 不是 sk- 開頭的 Key；全是數字，swapcase() 不會改變它。
_DIGITS = "27182818284590452353602874"


def _read(machine, path: str) -> bytes:
    return in_host(machine.container, "cat", path)


def _overwrite(machine, path: str, content: bytes) -> None:
    """改寫檔案內容，保留它原本的權限。"""
    in_host(machine.container, "sh", "-c", 'cat > "$1"', "sh", path, input=content)


def _files_with(machine, value: str) -> list[str]:
    """/workspace 底下含有 value 的檔案，連同擁有者與權限。value 由 stdin 傳入。"""
    find = 'grep -rlF -f /dev/stdin /workspace | sort | xargs -r stat -c "%U %a %n"'
    return in_host(machine.container, "sh", "-c", find, input=f"{value}\n".encode()).decode().splitlines()


def _deploy(machine, client_key, engine: str) -> str:
    """以目前的版本部署本機模型，回傳產生的 Key。"""
    app, model = _SERVED[engine]
    code, out, err = risu(
        "deploy", *ssh_options(machine, client_key), "--engine", engine, "--model-path", f"/models/{model}"
    )
    assert code == 0, out + err
    return _read(machine, f"{app}/secrets/api-key.txt").decode().strip()


# Basalt 部署腳本裡持有 Key、Key 檔內容或遮蔽前文字的變數名稱；主機的環境可能匯出同名的變數。
_SCRIPT_NAMES = ("API_KEY", "HIDDEN", "content", "line", "key", "out", "before", "reply", "BASH_REMATCH")

# 放在 PATH 最前面的 curl 與 sed：只記下自己的環境裡有沒有 Key（true 或 false），再執行原本的程式。
_RECORDERS = """
cat > /root/recorder-key
for tool in curl sed; do
  real="$(command -v "$tool")"
  printf '#!/bin/sh\\nif grep -qaF -f /root/recorder-key /proc/$$/environ; then r=true; else r=false; fi\\necho "$r %s" >> /root/recorder.log\\nexec %s "$@"\\n' "$tool" "$real" > "/usr/local/sbin/$tool"
  chmod 755 "/usr/local/sbin/$tool"
done
"""


def _processes_with(machine, value: str) -> list[str]:
    """環境變數裡含有 value 的程序名稱。value 由 stdin 傳入。"""
    find = (
        'cat > /root/pattern; for p in /proc/[0-9]*; do'
        ' grep -qaF -f /root/pattern "$p/environ" 2>/dev/null && cat "$p/comm"; done; rm /root/pattern'
    )
    return in_host(machine.container, "sh", "-c", find, input=f"{value}\n".encode()).decode().splitlines()


@pytest.mark.parametrize("engine", _SERVED)
def test_the_services_and_risu_key_use_the_key_without_the_blanks_around_it(new_host, client_key, engine):
    machine = new_host(environment={name: "x" for name in _SCRIPT_NAMES})
    container, host = machine.container, ssh_options(machine, client_key)
    app, _ = _SERVED[engine]
    before = _deploy(machine, client_key, engine)
    if engine != "vllm":
        # 引擎讀的副本，暫存檔的位置上有一個 link：它被換掉，不沿著它寫出去。
        in_host(container, "ln", "-sf", "/root/elsewhere", f"{app}/secrets/engine-api-key.txt.tmp")
    _overwrite(machine, f"{app}/secrets/api-key.txt", b"\r\n  \n \t" + _DIGITS.encode() + b" \t\r\n")
    if engine == "basalt":
        in_host(container, "sh", "-c", _RECORDERS, input=f"{_DIGITS}\n".encode())
        # 驗證請求的回覆含有 Key：腳本拿著這段回覆時啟動的程式也拿不到它。
        set_behaviour(container, "reply-text", f'{{"choices": [], "echo": "{_DIGITS}"}}')

    code, out, err = risu("restart", *host)
    assert code == 0, out + err
    assert shows_no_key(out + err, _DIGITS, before), out + err
    # Key 不在任何服務程序的環境裡，也不在腳本啟動的程式的環境裡。
    started = {"false curl", "false sed"}
    if engine == "basalt":
        recorded = set(in_host(container, "cat", "/root/recorder.log").decode().splitlines())
    else:
        recorded = started
    assert (_processes_with(machine, _DIGITS), recorded) == ([], started)

    refused = (None, "sk-wrong-key", before)
    assert gateway_status(container, "/v1/models", _DIGITS) == "200"
    assert [gateway_status(container, "/v1/models", key) for key in refused] == ["401"] * 3
    if engine == "vllm":
        # vLLM 的 port 只收內部金鑰。
        assert engine_status(container, "/v1/models", _DIGITS) == "401"
    else:
        assert engine_status(container, "/v1/models", _DIGITS) == "200"
        assert [engine_status(container, "/v1/models", key) for key in refused] == ["401"] * 3

    code, out, err = risu("key", *host)
    assert (code, out) == (0, _DIGITS + os.linesep), err

    expected = [f"root 600 {app}/caddy/Caddyfile", f"root 600 {app}/secrets/api-key.txt"]
    if engine != "vllm":
        expected.append(f"root 600 {app}/secrets/engine-api-key.txt")
    assert _files_with(machine, _DIGITS) == expected

    code, out, err = risu("stop", *host)
    assert code == 0, out + err
    assert _files_with(machine, _DIGITS) == expected[:2]
    in_host(container, "test", "!", "-e", "/root/elsewhere")


def _copy_model(machine, source: str, target: str) -> None:
    """在容器裡把本機模型複製到 target；target 由 stdin 傳入，可以含 Key。"""
    copy = 'IFS= read -r to && mkdir -p "$(dirname "$to")" && cp -r "$1" "$to"'
    in_host(machine.container, "sh", "-c", copy, "sh", f"/models/{source}", input=f"{target}\n".encode())


def test_model_paths_that_contain_a_key_without_sk_are_shown_without_it(new_host, client_key):
    machine = new_host()
    host = ssh_options(machine, client_key)
    _deploy(machine, client_key, "llama.cpp")
    _overwrite(machine, "/workspace/student-llm/secrets/api-key.txt", f"\r\n {_DIGITS} \r\n".encode())
    code, out, err = risu("restart", *host)
    assert code == 0, out + err

    existing, missing = f"/models/at-{_DIGITS}/local.gguf", f"/models/gone-{_DIGITS}/local.gguf"
    _copy_model(machine, "local.gguf", existing)
    for path, expected in ((existing, 0), (missing, 1)):
        code, out, err = risu("switch", *host, "--model-path", path)

        assert code == expected, out + err
        assert shows_no_key(out + err, _DIGITS), out + err
        assert f"{path.split(_DIGITS)[0]}[REDACTED]" in out + err, out + err


# 對服務而言不能用的 Key 檔。空檔、不存在與指向不存在的 link 照 v0.1.0 處理；64 KiB 是 risu key 傳回內容的上限。
_REFUSED_BY_SERVICES = [
    (case, lambda machine, path, content=content: _write(machine, path, content))
    for case, content in _UNUSABLE_CONTENTS
    if case not in ("空檔", "超過 64 KiB", "遠超過 64 KiB")
] + [
    (case, lambda machine, path, make=make: _put(machine, path, make))
    for case, make in (*_UNUSABLE_OTHERS, ("讀取失敗", 'ln -s /proc/self/mem "$1"'))
    if case in ("資料夾", "FIFO", "讀取失敗")
]


@pytest.mark.parametrize(
    "engine, process, saved, repository",
    [
        pytest.param(
            "llama.cpp", "llama-server", ["config.json"],
            ("--repo", "risu-test/llama", "--file", "model.gguf"), id="llama.cpp",
        ),
        pytest.param(
            "basalt", "basalt", ["risu.env", "basalt_config.json"],
            ("--repo", "risu-test/basalt", "--file", "model.basalt"), id="basalt",
        ),
    ],
)
def test_an_unusable_key_file_leaves_everything_as_it_was(new_host, client_key, engine, process, saved, repository):
    machine = new_host()
    container, host = machine.container, ssh_options(machine, client_key)
    app, _ = _SERVED[engine]
    key_file = f"{app}/secrets/api-key.txt"
    key = _deploy(machine, client_key, engine)
    kept = [f"{app}/{name}" for name in (*saved, "caddy/Caddyfile", "secrets/engine-api-key.txt")]

    def chats() -> int:
        names = "llama-server" if engine == "llama.cpp" else engine
        return sum(event["event"] == "chat" for event in events(container, names))

    def state() -> tuple:
        return (
            pids_named(container, process), pids_named(container, "caddy*"),
            [_read(machine, path) for path in kept], chats(),
        )

    def key_file_state() -> bytes:
        describe = 'stat -c "%F %N" "$1"; if [ -f "$1" ]; then sha256sum "$1" 2>/dev/null || true; fi'
        return in_host(container, "sh", "-c", describe, "sh", key_file)

    before = state()

    def refused(case: str, *words: str) -> None:
        """指令以一則指出 Key 檔的訊息失敗；沒有對話請求，沒有任何東西改變。"""
        file_before = key_file_state()
        code, out, err = risu(words[0], *host, *words[1:])
        assert code == 1, (case, words, out + err)
        assert len([line for line in (out + err).splitlines() if key_file in line]) == 1, (case, out + err)
        assert shows_no_key(out + err, key, _KEY), (case, out + err)
        assert key_file_state() == file_before, case
        assert state() == before, (case, words)

    cases = dict(_REFUSED_BY_SERVICES)
    for case, make in cases.items():
        make(machine, key_file)
        refused(case, "verify")
    for case in ("兩行", "資料夾", "讀取失敗"):
        cases[case](machine, key_file)
        refused(case, "restart")

    cases["其他字元"](machine, key_file)
    refused("其他字元", "switch", "--engine", engine, *repository)
    # 在下載與安裝任何東西之前就停下。
    downloaded = "/workspace/models /workspace/student-llm/hf-venv" if engine == "llama.cpp" else f"{app}/models"
    assert in_host(container, "sh", "-c", f"find {downloaded} -type f 2>/dev/null || true") == b""

    assert gateway_status(container, "/v1/models", key) == "200"
    assert engine_status(container, "/v1/models", key) == "200"


@pytest.mark.parametrize("make", ["true", ': > "$1"'], ids=["不存在", "空檔"])
def test_basalt_says_that_earlier_keys_are_invalid_when_it_creates_a_new_one(new_host, client_key, make):
    machine = new_host()
    container, host = machine.container, ssh_options(machine, client_key)
    before = _deploy(machine, client_key, "basalt")
    key_file = "/workspace/basalt-llm/secrets/api-key.txt"
    _put(machine, key_file, make)

    code, out, err = risu("restart", *host)

    assert code == 0, out + err
    key = _read(machine, key_file).decode().strip()
    (warning,) = [line for line in err.splitlines() if "失效" in line]
    assert "先前發出的 Key" in warning and "risu key" in warning, warning
    assert shows_no_key(out + err, key, before), out + err
    assert gateway_status(container, "/v1/models", key) == "200"
    assert gateway_status(container, "/v1/models", before) == "401"


# ---------- 記錄檔與回覆裡的文字 ----------

# 不是 sk- 開頭、超過 16 個字元的 Key。
_PLAIN = "Class_room-2026-Key-A7"
_COLOURED = f"{_PLAIN[:9]}\x1b[31m{_PLAIN[9:]}\x1b[0m"
_BASALT_KEY_FILE = "/workspace/basalt-llm/secrets/api-key.txt"


def _earlier_run(machine, log: str) -> None:
    """在記錄檔裡留下前一次啟動的訊息。"""
    in_host(machine.container, "sh", "-c", 'echo "前一次啟動的訊息" >> "$1"', "sh", log)


def test_the_log_of_an_engine_that_ends_while_loading_is_shown_without_keys(new_host, client_key):
    machine = new_host()
    host = ssh_options(machine, client_key)
    before = _deploy(machine, client_key, "basalt")
    _overwrite(machine, _BASALT_KEY_FILE, f"{_PLAIN}\n".encode())
    _earlier_run(machine, "/workspace/basalt-llm/logs/basalt.log")
    set_behaviour(
        machine.container, "log-text",
        f"模型載入失敗：記憶體不足\n目前 {_PLAIN}\n先前 {before}\n上色 {_COLOURED}",
    )

    code, out, err = risu("restart", *host)

    assert code == 1, out + err
    assert shows_no_key(out + err, _PLAIN, before), out + err
    for shown in ("模型載入失敗：記憶體不足", "目前 [REDACTED]", "先前 [REDACTED]", "上色 [REDACTED]", "basalt 啟動後隨即結束"):
        assert shown in err, (shown, err)
    assert "\x1b" not in err and "[31m" not in err, err
    # 只有這次啟動寫下的內容。
    assert "前一次啟動的訊息" not in err, err


# 占住 Gateway 的 port：收連線但永遠不回應。
_HOLD_PORT = """
import socket, sys, time
server = socket.socket()
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("0.0.0.0", int(sys.argv[1])))
server.listen(64)
time.sleep(600)
"""


def test_the_log_of_a_gateway_that_cannot_start_shows_only_this_start(new_host, client_key):
    machine = new_host()
    container, host = machine.container, ssh_options(machine, client_key)
    key = _deploy(machine, client_key, "basalt")
    code, out, err = risu("stop", *host)
    assert code == 0, out + err
    subprocess.run(
        ["docker", "exec", "-d", container, "python3", "-c", _HOLD_PORT, str(GATEWAY_PORT)], check=True, timeout=30
    )
    deadline = time.monotonic() + 20
    while GATEWAY_PORT not in listening_ports(container):
        assert time.monotonic() < deadline, "占住 port 的程式沒有開始監聽"
        time.sleep(0.2)
    _earlier_run(machine, "/workspace/basalt-llm/logs/caddy.log")

    code, out, err = risu("restart", *host)

    assert code == 1, out + err
    assert "address already in use" in err and "caddy 啟動後隨即結束" in err, err
    assert shows_no_key(out + err, key), out + err
    assert "前一次啟動的訊息" not in err, err


def test_a_reply_without_choices_is_shown_on_one_line_without_keys(new_host, client_key):
    machine = new_host()
    host = ssh_options(machine, client_key)
    before = _deploy(machine, client_key, "basalt")
    _overwrite(machine, _BASALT_KEY_FILE, f"{_PLAIN}\n".encode())
    code, out, err = risu("restart", *host)
    assert code == 0, out + err
    head = f"reason=broken\nsecond-line present={_PLAIN} earlier={before} coloured={_COLOURED} "
    # 最後一把 Key 跨在回覆第 300 個字元上，訊息只取回覆的前 300 個字元。
    reply = head + "x" * (285 - len(head)) + _PLAIN + " end"
    set_behaviour(machine.container, "reply-text", reply)

    code, out, err = risu("verify", *host)

    assert code == 1, out + err
    assert shows_no_key(out + err, _PLAIN, before), out + err
    (line,) = [line for line in err.splitlines() if "驗證失敗：回應不含 choices" in line]
    for shown in ("reason=broken second-line", "present=[REDACTED]", "earlier=[REDACTED]", "coloured=[REDACTED]"):
        assert shown in line, (shown, line)
    assert "\x1b" not in err and "[31m" not in err, err
