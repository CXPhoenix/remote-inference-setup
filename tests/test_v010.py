"""v0.1.0 fixture：凍結的腳本經 SSH 建立健康的 Deployment，目前的 risu 能操作它，只有 risu key 顯示 Key。"""

import hashlib
import shlex

import pytest

from probes import (
    ENGINE_PORT, GATEWAY_PORT, gateway_status, in_host, listening_ports, loaded_model, shows_no_key,
)
from risu_cli import command_words, risu, ssh_options
from stand_ins import models
from v010 import FOLDER

# commit 6f55788032aec1a5b47bce82576f826f54ede6a0 的內容。
_FROZEN = {
    "deploy_student_llama.sh": "49ca519a9c352864a355ecce8a0a9c9db39f2d5848f0090d2f3b1a0d383684fd",
    "deploy_basalt.sh": "1ad72f877052774f5015bffaa7b8528dfd9cbdfe4c57397fca9afadac241a3c4",
    "env_prelude.sh": "17c2761e8a2a0a7979f2bd3e5e47e14e373339572bef79ac4a78cd6c7c60a1d5",
}


def test_the_frozen_v010_files_are_unchanged():
    for name, digest in _FROZEN.items():
        assert hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == digest, name


@pytest.mark.parametrize(
    "engine, script, app, repo, file, weights",
    [
        pytest.param(
            "llama.cpp", "deploy_student_llama.sh", "student-llm", "risu-test/llama", "model.gguf", None,
            id="llama.cpp",
        ),
        pytest.param(
            "vllm", "deploy_student_llama.sh", "student-llm", "risu-test/vllm", None, "model.safetensors",
            id="vllm",
        ),
        pytest.param(
            "basalt", "deploy_basalt.sh", "basalt-llm", "risu-test/basalt", "model.basalt", None,
            id="basalt",
        ),
    ],
)
def test_a_v010_deployment_serves_the_older_revision_and_gives_its_key(
    new_host, client_key, v010_deployment, engine, script, app, repo, file, weights
):
    machine = new_host()
    container = machine.container

    v010_deployment(machine, engine)

    assert in_host(container, "cat", f"/workspace/risu/{script}") == (FOLDER / script).read_bytes()
    assert {ENGINE_PORT, GATEWAY_PORT} <= listening_ports(container)
    key = in_host(container, "cat", f"/workspace/{app}/secrets/api-key.txt").decode().strip()
    assert gateway_status(container, "/v1/models") == "401"
    assert gateway_status(container, "/v1/models", key) == "200"

    # 部署時 main 指向較舊的版本，之後才移到較新的版本。
    _, path = loaded_model(container, engine, key)
    loaded = f"{path}/{weights}" if weights else path
    assert in_host(container, "cat", loaded) == models.REPOS[repo][models.OLDER][weights or file]
    assert in_host(container, "cat", "/opt/risu-test/hub/main").decode().strip() == models.NEWER

    code, out, err = risu("key", *ssh_options(machine, client_key))
    assert (code, out.strip()) == (0, key), err


_KEY_HINT = "要顯示 API Key："


@pytest.mark.parametrize(
    "engine, app, model",
    [
        pytest.param("llama.cpp", "student-llm", "local.gguf", id="llama.cpp"),
        pytest.param("vllm", "student-llm", "local-transformers", id="vllm"),
        pytest.param("basalt", "basalt-llm", "local.basalt", id="basalt"),
    ],
)
def test_the_commands_work_on_a_v010_deployment_without_showing_its_key(
    new_host, client_key, v010_deployment, engine, app, model
):
    machine = new_host()
    container, host = machine.container, ssh_options(machine, client_key)
    v010_deployment(machine, engine, {"MODEL_SOURCE": "local", "LOCAL_MODEL_PATH": f"/models/{model}"})
    key_file = f"/workspace/{app}/secrets/api-key.txt"
    original = in_host(container, "cat", key_file)
    key = original.decode().strip()
    secrets = [key]
    if engine == "vllm":
        secrets.append(in_host(container, "cat", f"/workspace/{app}/secrets/vllm-backend.key").decode().strip())

    def run(*words: str, expected: int = 0) -> str:
        """執行一個不是 key 的指令：Key 檔沒有變動，輸出沒有任何 Key。"""
        code, out, err = risu(words[0], *host, *words[1:])
        assert code == expected, (words, out + err)
        assert in_host(container, "cat", key_file) == original, words
        assert shows_no_key(out + err, *secrets), (words, out + err)
        return out + err

    def follow_the_key_hint(output: str, *chosen: str) -> None:
        """訊息裡的指令帶同一組參數，執行它印出原來的 Key。"""
        hints = [line.split(_KEY_HINT, 1)[1] for line in output.splitlines() if _KEY_HINT in line]
        assert len(hints) == 1, output
        program, *words = shlex.split(hints[0])
        assert (program, words) == ("risu", command_words(machine, client_key, "key", *chosen)), hints[0]
        code, out, err = risu(*words)
        assert (code, out.strip()) == (0, key), err

    run("status")
    run("verify")
    code, out, err = risu("key", *host)
    assert (code, out.strip()) == (0, key), err

    follow_the_key_hint(run("deploy", "--engine", engine, "--model-path", f"/models/{model}"), "--engine", engine)

    if engine == "vllm":
        # 腳本接受的最短內部金鑰；restart 之後的服務使用它，訊息同樣不顯示它。
        secrets[1] = "sk-Zq3Vb7Nw9Xc2Lm5Kj8Hg4Fd6Sa1Pt0Yr"
        backend_key = f"/workspace/{app}/secrets/vllm-backend.key"
        in_host(container, "sh", "-c", 'cat > "$1"', "sh", backend_key, input=f"{secrets[1]}\n".encode())
    follow_the_key_hint(run("restart"))
    assert gateway_status(container, "/v1/models", key) == "200"

    # 路徑裡含 Key（vLLM 再加內部金鑰）與 U+202E 的模型。路徑由 stdin 傳進容器。
    with_keys = f"/models/at-{'/'.join(secrets)}\u202e/{model}"
    copy = 'IFS= read -r to && mkdir -p "$(dirname "$to")" && cp -r "$1" "$to"'
    in_host(container, "sh", "-c", copy, "sh", f"/models/{model}", input=f"{with_keys}\n".encode())

    switched = run("switch", "--engine", engine, "--model-path", with_keys)
    assert "\u202e" not in switched, switched
    if engine != "basalt":
        assert "[REDACTED]" in switched, switched
    follow_the_key_hint(switched, "--engine", engine)
    assert gateway_status(container, "/v1/models", key) == "200"
    run("status")

    # 模型不存在的 switch 失敗；訊息仍看得懂是哪一類路徑，服務照常。
    missing = with_keys.replace("/models/at-", "/models/gone-")
    failed = run("switch", "--engine", engine, "--model-path", missing, expected=1)
    assert "\u202e" not in failed and "/models/gone-[REDACTED]" in failed, failed
    assert gateway_status(container, "/v1/models", key) == "200"
    run("status")

    run("stop")
    code, out, err = risu("key", *host)
    assert (code, out.strip()) == (0, key), err
    assert in_host(container, "cat", key_file) == original
