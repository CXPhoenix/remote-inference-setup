"""三種 Inference Engine 的首次部署：真的 risu、sshd 與 Caddy，引擎與模型下載站是替身。"""

import pytest

from probes import ENGINE_PORT, GATEWAY_PORT, gateway_status, in_host, listening_ports, loaded_model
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

    code, out, err = risu("status", *host)
    assert code == 0, out + err
    # 同一行要同時指出引擎與 running：只有 Gateway 在執行時不算。
    shown = (out + err).lower().splitlines()
    assert any(process in line and "running" in line for line in shown), out + err

    code, out, err = risu("key", *host)
    assert code == 0, err
    key = out.strip()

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
    assert not listening_ports(name) & {ENGINE_PORT, GATEWAY_PORT}

    code, out, err = risu("key", *host)
    assert (code, out.strip()) == (0, key), err
