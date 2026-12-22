"""照 v0.1.0 指令列的做法建立 Deployment：只用凍結的檔案與 asyncssh，不匯入 risu。"""

import asyncio
import shlex
import warnings
from pathlib import Path

import asyncssh

from probes import in_host, point_main
from stand_ins import models

FOLDER = Path(__file__).parent / "v0_1_0"

# 引擎 -> (腳本, 模型倉庫, 倉庫內的檔名)
_ENGINES = {
    "llama.cpp": ("deploy_student_llama.sh", "risu-test/llama", "model.gguf"),
    "vllm": ("deploy_student_llama.sh", "risu-test/vllm", None),
    "basalt": ("deploy_basalt.sh", "risu-test/basalt", "model.basalt"),
}

# 部署前先把快取的 Caddy 壓縮檔解到 bin/，fixture 不需要下載 Caddy。
_UNPACK_CADDY = (
    "cd /workspace/basalt-llm && mkdir -p bin && chmod 700 bin && "
    "tar -xzOf cache/caddy_2.11.9_linux_amd64.tar.gz caddy > bin/caddy-2.11.9 && chmod 700 bin/caddy-2.11.9"
)


def _frozen(name: str) -> str:
    return (FOLDER / name).read_bytes().decode("utf-8")


def _settings(engine: str, extra: dict[str, str]) -> dict[str, str]:
    """`deploy --engine E --repo R [--file F]` 送出的環境變數與順序；extra 另外加上或取代。"""
    _, repo, file = _ENGINES[engine]
    settings = {"EXPECTED_CPU_ARCH": "amd64"}
    if engine != "basalt":
        settings["INFERENCE_ENGINE"] = engine
    if extra.get("MODEL_SOURCE") == "local":
        settings["MODEL_SOURCE"] = "local"
    else:
        settings |= {"MODEL_SOURCE": "huggingface", "MODEL_REPO": repo}
        if file:
            settings["MODEL_FILE"] = file
    settings["MODEL_NAME"] = "class-llm"
    return settings | extra


async def _run(machine, client_key, script: str, settings: dict[str, str]) -> None:
    path = f"/workspace/risu/{script}"
    quoted = shlex.quote(path)
    lines = [_frozen("env_prelude.sh"), "set -euo pipefail"]
    lines += [f"export {key}={shlex.quote(value)}" for key, value in settings.items()]
    lines += [f"script={quoted}", 'exec bash "$script" deploy </dev/null']

    async with asyncssh.connect(
        "127.0.0.1", port=machine.port, username="root", client_keys=[str(client_key)],
        known_hosts=str(machine.known_hosts), connect_timeout=10,
        # 不把 agent 或 X11 轉給容器，和 risu 一樣。
        agent_forwarding=False, x11_forwarding=False,
    ) as connection:
        upload = (
            f"umask 077 && d=\"$(dirname {quoted})\" && mkdir -p \"$d\" && "
            f"[ ! -L \"$d\" ] && [ -O \"$d\" ] && chmod 700 \"$d\" && "
            f"rm -f {quoted}.tmp && cat > {quoted}.tmp && "
            f"chmod 700 {quoted}.tmp && mv -f {quoted}.tmp {quoted}"
        )
        await connection.run(upload, input=_frozen(script), check=True, request_pty=False, timeout=60)
        # 這個 fixture 提供健康的 Deployment：第一次沒有成功時再執行一次。
        failures = []
        for _ in range(2):
            result = await connection.run(
                "bash -s", input="\n".join(lines) + "\n", request_pty=False,
                encoding="utf-8", errors="replace", timeout=600,
            )
            if result.exit_status == 0:
                if failures:
                    warnings.warn(f"v0.1.0 的部署第二次才成功。第一次{failures[0]}")
                return
            failures.append(
                f"以 {result.exit_status} 結束。\nstdout：\n{result.stdout}\nstderr：\n{result.stderr}"
            )
    raise RuntimeError("v0.1.0 的部署兩次都沒有成功。\n" + "\n".join(failures))


def deploy(machine, client_key, engine: str, settings: dict[str, str] | None = None) -> None:
    """部署期間 main 指向較舊的版本，結束後移到較新的版本。"""
    script, _, _ = _ENGINES[engine]
    if engine == "basalt":
        in_host(machine.container, "sh", "-c", _UNPACK_CADDY)
    point_main(machine.container, models.OLDER)
    asyncio.run(_run(machine, client_key, script, _settings(engine, settings or {})))
    point_main(machine.container, models.NEWER)
