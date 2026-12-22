"""v0.1.0 fixture：凍結的腳本經 SSH 建立健康的 Deployment，目前的 risu 讀得到它的 Key。"""

import hashlib

import pytest

from probes import ENGINE_PORT, GATEWAY_PORT, gateway_status, in_host, listening_ports, loaded_model
from risu_cli import risu, ssh_options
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
