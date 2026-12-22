# v0.1.0 的凍結檔案

v0.1.0 在 Remote Host 上執行的部署腳本與包裝內容，逐 byte 取自 commit `6f55788032aec1a5b47bce82576f826f54ede6a0`。測試用它們建立 v0.1.0 的 Deployment（見 `tests/v010.py`）。

上表以外的步驟不是凍結的檔案，由 `tests/v010.py` 重現：上傳腳本的指令、`set -euo pipefail` 與各個 `export` 行、`exec bash "$script" deploy`，以及 `deploy` 送出的環境變數與順序。

**這個資料夾裡的腳本永遠不可修改。** 目前版本的腳本在 `src/risu/remote/`。

| 檔案 | 來源 | SHA-256 |
|---|---|---|
| `deploy_student_llama.sh` | `src/risu/remote/deploy_student_llama.sh` | `49ca519a9c352864a355ecce8a0a9c9db39f2d5848f0090d2f3b1a0d383684fd` |
| `deploy_basalt.sh` | `src/risu/remote/deploy_basalt.sh` | `1ad72f877052774f5015bffaa7b8528dfd9cbdfe4c57397fca9afadac241a3c4` |
| `env_prelude.sh` | `src/risu/preflight.py` 的 `ENV_PRELUDE` 字串內容 | `17c2761e8a2a0a7979f2bd3e5e47e14e373339572bef79ac4a78cd6c7c60a1d5` |
