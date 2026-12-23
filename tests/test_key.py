"""risu key 印出 Key 本身，不然就說明原因；服務與 risu key 用同一個值，訊息裡不顯示 Key。"""

import os
import shlex

import pytest

from probes import engine_status, events, gateway_status, in_host, pids_named, set_behaviour, shows_no_key
from risu_cli import command_words, risu, ssh_options

_DEPLOYMENTS = {
    "llama.cpp": ("/workspace/student-llm/config.json", "/workspace/student-llm/secrets/api-key.txt"),
    "basalt": ("/workspace/basalt-llm/risu.env", "/workspace/basalt-llm/secrets/api-key.txt"),
}

_KEY = "sk-risu-7Hq2mVx9RtB4nLc8JdW3pZs6YfK1aQe5"
# (說明, Key 檔的內容, risu key 印出的值)
_USABLE = [
    ("結尾換行", f"{_KEY}\n".encode(), _KEY),
    ("前後的空白與 CRLF", f"\r\n \t\n  {_KEY} \t\r\n\n".encode(), _KEY),
    ("不是 sk- 開頭", b"Class_room-2026\n", "Class_room-2026"),
]


# 除了空檔，內容都含 _KEY，才看得出訊息有沒有帶出內容。
_UNUSABLE_CONTENTS = [
    ("空檔", b""),
    ("兩行", f"{_KEY}\n{_KEY}\n".encode()),
    ("其他字元", f"{_KEY}.old\n".encode()),
    ("BOM", b"\xef\xbb\xbf" + _KEY.encode() + b"\n"),
]
# (說明, 建立它的指令)；$1 是 Key 檔的路徑。
_UNUSABLE_OTHERS = [("不存在", "true"), ("資料夾", 'mkdir "$1"')]
# 一般檔案，但讀它連 root 都會失敗。
_UNREADABLE = 'ln -s /proc/self/mem "$1"'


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

    for index, (case, content, key) in enumerate(_USABLE):
        _write(fresh_host_b, key_file, content)
        chosen = () if index else ("--engine", engine)
        code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), *chosen)

        assert (code, out) == (0, key + os.linesep), (case, err)


def test_key_refuses_an_unusable_or_unreadable_key_file(fresh_host_b, client_key):
    state_file, key_file = _DEPLOYMENTS["llama.cpp"]
    _write(fresh_host_b, state_file, b"saved\n")
    cases = [(case, lambda content=content: _write(fresh_host_b, key_file, content)) for case, content in _UNUSABLE_CONTENTS]
    cases += [(case, lambda make=make: _put(fresh_host_b, key_file, make)) for case, make in _UNUSABLE_OTHERS]

    for index, (case, prepare) in enumerate(cases):
        prepare()
        chosen = () if index else ("--engine", "llama.cpp")
        code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), *chosen)

        assert (code, out) == (1, ""), (case, err)
        assert key_file in err and shows_no_key(err, _KEY), (case, err)
        hints = [shlex.split(line.removeprefix("執行：")) for line in err.splitlines() if line.startswith("執行：")]
        expected = ["risu", *command_words(fresh_host_b, client_key, "restart", *chosen)]
        assert hints == [expected], (case, err)

    # 讀不到是另一則訊息。
    _put(fresh_host_b, key_file, _UNREADABLE)
    code, out, err = risu("key", *ssh_options(fresh_host_b, client_key))
    assert (code, out) == (1, ""), err
    assert f"讀不到 API Key 檔：{key_file}" in err, err


def test_key_without_saved_settings_reports_no_deployment(fresh_host_b, client_key):
    state_file, key_file = _DEPLOYMENTS["llama.cpp"]
    # 只有另一個家族部署過。
    other_state, other_key = _DEPLOYMENTS["basalt"]
    _write(fresh_host_b, other_state, b"saved\n")
    _write(fresh_host_b, other_key, f"{_KEY}\n".encode())

    for present in (False, True):
        if present:
            _write(fresh_host_b, key_file, f"{_KEY}\n".encode())
        code, out, err = risu("key", *ssh_options(fresh_host_b, client_key), "--engine", "llama.cpp")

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


def test_key_with_text_from_the_login_shell(fresh_host_b, client_key):
    state_file, key_file = _DEPLOYMENTS["llama.cpp"]
    _write(fresh_host_b, state_file, b"saved\n")
    _write(fresh_host_b, key_file, f"{_KEY}\n".encode())

    _write(fresh_host_b, "/root/.bashrc", b"printf 'Welcome to the GPU box'\n")
    code, out, err = risu("key", *ssh_options(fresh_host_b, client_key))
    assert (code, out) == (0, _KEY + os.linesep), err

    # login shell 印完自己的文字就結束，RISU 的指令沒有執行。
    _write(fresh_host_b, "/root/.bashrc", f"printf 'Welcome {_KEY}\\n'; exit 0\n".encode())
    code, out, err = risu("key", *ssh_options(fresh_host_b, client_key))
    assert (code, out) == (2, ""), err
    assert "輸出格式錯誤" in err and shows_no_key(err, _KEY), err


# ---------- 服務與 risu key 用同一個值 ----------

_SERVED = {
    "llama.cpp": ("/workspace/student-llm", "local.gguf"),
    "vllm": ("/workspace/student-llm", "local-transformers"),
    "basalt": ("/workspace/basalt-llm", "local.basalt"),
}
# 不是 sk- 開頭的手寫 Key。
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


@pytest.mark.parametrize("engine", _SERVED)
def test_the_services_and_risu_key_use_the_key_without_the_blanks_around_it(new_host, client_key, engine):
    machine = new_host()
    container, host = machine.container, ssh_options(machine, client_key)
    app, _ = _SERVED[engine]
    before = _deploy(machine, client_key, engine)
    if engine == "llama.cpp":
        # 設定相同的 deploy：Key 沒有改就不重啟引擎，改過就讓服務換成新的 Key。
        running = pids_named(container, "llama-server")
        _deploy(machine, client_key, engine)
        assert pids_named(container, "llama-server") == running
        _overwrite(machine, f"{app}/secrets/api-key.txt", f"{_PLAIN}\n".encode())
        assert _deploy(machine, client_key, engine) == _PLAIN
        assert [gateway_status(container, "/v1/models", key) for key in (_PLAIN, before)] == ["200", "401"]
        before = _PLAIN
    padded = b"\r\n  \n \t" + _DIGITS.encode() + b" \t\r\n"
    _overwrite(machine, f"{app}/secrets/api-key.txt", padded)

    code, out, err = risu("restart", *host)
    assert code == 0, out + err
    assert shows_no_key(out + err, _DIGITS, before), out + err
    assert _read(machine, f"{app}/secrets/api-key.txt") == padded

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

    if engine == "llama.cpp":
        # 路徑裡含手寫的 Key：訊息裡只遮蔽它。
        existing, missing = f"/models/at-{_DIGITS}/local.gguf", f"/models/gone-{_DIGITS}/local.gguf"
        _copy_model(machine, "local.gguf", existing)
        for path, status in ((existing, 0), (missing, 1)):
            code, out, err = risu("switch", *host, "--model-path", path)

            assert code == status, out + err
            assert shows_no_key(out + err, _DIGITS), out + err
            assert f"{path.split(_DIGITS)[0]}[REDACTED]" in out + err, out + err


def _copy_model(machine, source: str, target: str) -> None:
    """在容器裡把本機模型複製到 target；target 由 stdin 傳入，可以含 Key。"""
    copy = 'IFS= read -r to && mkdir -p "$(dirname "$to")" && cp -r "$1" "$to"'
    in_host(machine.container, "sh", "-c", copy, "sh", f"/models/{source}", input=f"{target}\n".encode())


# 對服務而言不能用的 Key 檔。
_REFUSED_BY_SERVICES = {
    "兩行": lambda machine, path: _write(machine, path, f"{_KEY}\n{_KEY}\n".encode()),
    "其他字元": lambda machine, path: _write(machine, path, f"{_KEY}.old\n".encode()),
    "資料夾": lambda machine, path: _put(machine, path, 'mkdir "$1"'),
    "讀取失敗": lambda machine, path: _put(machine, path, _UNREADABLE),
}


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

    for case, make in _REFUSED_BY_SERVICES.items():
        make(machine, key_file)
        refused(case, "verify")
    for case in ("兩行", "讀取失敗"):
        _REFUSED_BY_SERVICES[case](machine, key_file)
        refused(case, "restart")

    _REFUSED_BY_SERVICES["其他字元"](machine, key_file)
    refused("其他字元", "switch", "--engine", engine, *repository)
    # 在下載與安裝任何東西之前就停下。
    downloaded = "/workspace/models /workspace/student-llm/hf-venv" if engine == "llama.cpp" else f"{app}/models"
    assert in_host(container, "sh", "-c", f"find {downloaded} -type f 2>/dev/null || true") == b""

    assert gateway_status(container, "/v1/models", key) == "200"
    assert engine_status(container, "/v1/models", key) == "200"


def test_basalt_says_that_earlier_keys_are_invalid_when_it_creates_a_new_one(new_host, client_key):
    machine = new_host()
    container, host = machine.container, ssh_options(machine, client_key)
    before = _deploy(machine, client_key, "basalt")
    key_file = "/workspace/basalt-llm/secrets/api-key.txt"
    _put(machine, key_file, "true")

    code, out, err = risu("restart", *host)

    assert code == 0, out + err
    key = _read(machine, key_file).decode().strip()
    (warning,) = [line for line in err.splitlines() if "失效" in line]
    assert "先前發出的 Key" in warning and "risu key" in warning, warning
    assert shows_no_key(out + err, key, before), out + err
    assert gateway_status(container, "/v1/models", key) == "200"
    assert gateway_status(container, "/v1/models", before) == "401"


# 不是 sk- 開頭的手寫 Key。
_PLAIN = "Class_room-2026-Key-A7"


def test_basalt_shows_a_reply_and_the_engine_log_without_keys(new_host, client_key):
    machine = new_host()
    host = ssh_options(machine, client_key)
    before = _deploy(machine, client_key, "basalt")
    _overwrite(machine, "/workspace/basalt-llm/secrets/api-key.txt", f"{_PLAIN}\n".encode())
    code, out, err = risu("restart", *host)
    assert code == 0, out + err
    head = f"reason=broken\nsecond-line present={_PLAIN} earlier={before} "
    # 最後一把 Key 跨在回覆第 300 個字元上，訊息只取回覆的前 300 個字元。
    set_behaviour(machine.container, "reply-text", head + "x" * (285 - len(head)) + _PLAIN + " end")

    code, out, err = risu("verify", *host)

    assert code == 1, out + err
    assert shows_no_key(out + err, _PLAIN, before), out + err
    (line,) = [line for line in err.splitlines() if "驗證失敗：回應不含 choices" in line]
    for shown in ("reason=broken second-line", "present=[REDACTED]", "earlier=[REDACTED]"):
        assert shown in line, (shown, line)

    # 引擎載入中結束：記錄檔裡的原因照常顯示。
    set_behaviour(machine.container, "log-text", f"模型載入失敗：記憶體不足\n目前 {_PLAIN}\n先前 {before}")

    code, out, err = risu("restart", *host)

    assert code == 1, out + err
    assert shows_no_key(out + err, _PLAIN, before), out + err
    for shown in ("模型載入失敗：記憶體不足", "目前 [REDACTED]", "先前 [REDACTED]", "basalt 啟動後隨即結束"):
        assert shown in err, (shown, err)
