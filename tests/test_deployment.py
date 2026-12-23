"""三種 Inference Engine 的首次部署：真的 risu、sshd 與 Caddy，引擎與模型下載站是替身。"""

import re
import shlex

import pytest

from probes import (
    ENGINE_PORT, GATEWAY_PORT, gateway_status, in_host, listening_ports, loaded_model, shows_no_key,
)
from risu_cli import risu, ssh_options
from stand_ins import models


@pytest.mark.parametrize(
    "engine, process, repo, file, weights",
    [
        pytest.param("llama.cpp", "llama", "risu-test/llama", "model.gguf", None, id="llama.cpp"),
        pytest.param("vllm", "vllm", "risu-test/vllm", None, "model.safetensors", id="vllm"),
        pytest.param("basalt", "basalt", "risu-test/basalt", "model.basalt", None, id="basalt"),
    ],
)
def test_first_deployment_serves_the_newer_revision_until_stopped(
    new_host, client_key, engine, process, repo, file, weights
):
    machine = new_host()
    name, host = machine.container, ssh_options(machine, client_key)
    source = ["--repo", repo] + (["--file", file] if file else [])

    code, out, err = risu("preflight", *host, "--engine", engine)
    assert code == 0, out + err

    code, out, err = risu("deploy", *host, "--engine", engine, *source)
    assert code == 0, out + err
    printed, completion = out + err, out

    code, out, err = risu("status", *host)
    assert code == 0, out + err
    # 要引擎自己那一行的明確狀態：「not running」、「stopped」與只有 Gateway 在執行都不算。
    assert re.search(rf"^{process}: running\b", out + err, re.MULTILINE), out + err
    printed += out + err

    code, out, err = risu("preflight", *host, "--engine", engine)
    assert code == 0, out + err
    printed += out + err

    code, out, err = risu("key", *host)
    assert code == 0, err
    key = out.strip()
    # vLLM 的 Gateway 另外用一把內部金鑰和引擎溝通。
    secrets = [key]
    if engine == "vllm":
        secrets.append(in_host(name, "cat", "/workspace/student-llm/secrets/vllm-backend.key").decode().strip())
    assert shows_no_key(printed, *secrets), printed

    # 完成訊息給的指令可以直接執行，印出同一把 Key。
    commands = [line.removeprefix("完成。要顯示 API Key：") for line in completion.splitlines() if line.startswith("完成。要顯示 API Key：")]
    assert len(commands) == 1, completion
    program, *words = shlex.split(commands[0])
    assert (program, words[0], words[-2:]) == ("risu", "key", ["--engine", engine]), commands[0]
    code, out, err = risu(*words)
    assert (code, out.strip()) == (0, key), err

    alias, path = loaded_model(name, engine, key)
    assert alias == "class-llm"
    # weights 是模型目錄裡的權重檔；單檔模型的路徑就是檔案本身。
    loaded = f"{path}/{weights}" if weights else path
    assert in_host(name, "cat", loaded) == models.REPOS[repo][models.NEWER][weights or file]

    assert gateway_status(name, "/v1/models") == "401"
    assert gateway_status(name, "/v1/models", "sk-wrong-key") == "401"
    assert gateway_status(name, "/v1/models", key) == "200"
    assert gateway_status(name, "/health", key) == "404"

    code, out, err = risu("stop", *host)
    assert code == 0, out + err
    assert shows_no_key(out + err, *secrets), out + err
    assert not listening_ports(name) & {ENGINE_PORT, GATEWAY_PORT}

    code, out, err = risu("key", *host)
    assert (code, out.strip()) == (0, key), err
