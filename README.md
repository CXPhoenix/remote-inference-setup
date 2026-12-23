# RISU - Remote Inference Setup

![RISU：松鼠用筆電操作，尾巴化為發光的網路線，接上遠端的伺服器機櫃。](docs/assets/banner.jpg)

[![License: MIT](https://img.shields.io/github/license/CXPhoenix/remote-inference-setup)](LICENSE)
[![Status: planning](https://img.shields.io/badge/status-v0.1.0-blue)](AGENTS.md#project-charter)
[![Python 3.14+](https://img.shields.io/badge/Python-3.14%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/managed_with-uv-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![harness-agile 0.6.0](https://img.shields.io/badge/harness--agile-0.6.0-476c63)](https://github.com/CXPhoenix/harness-agile)

透過網路（預設 SSH）在遠端機器上開啟與設定 inference service 的 Python 工具，提供 CLI、TUI 與 GUI。

## 快速開始（v0.1.0）

v0.1.0 只有 CLI。遠端主機需要 Linux x86_64、NVIDIA GPU 與 root 權限（ARM64 的 GB10／DGX Spark 這一版還不支援）。支援三種推論引擎，前面一律由 Caddy 驗證 API Key：

| `--engine` | 模型格式 | 遠端主機需要先有 |
|---|---|---|
| `llama.cpp`（預設） | 單檔 `.gguf`（不支援分片的 `-00001-of-0000N`） | `llama-server`；沒有的話先執行 `risu prepare <host>` 安裝 |
| `vllm` | Transformers 模型目錄 | `vllm`；沒有的話先執行 `risu prepare <host> --engine vllm` 安裝 |
| `basalt` | 單檔 `.basalt` | Blackwell GPU（例如 RTX 5090）；Basalt 本體與 CUDA 13 的 cuBLAS 由 RISU 下載 |

你的電腦需要 [uv](https://docs.astral.sh/uv/)。下面的 `<host>` 寫成 `root@主機 -p 連接埠`，或 `~/.ssh/config` 裡的別名。

```bash
# 0. 先用 ssh 連一次並確認主機指紋，讓它寫入 known_hosts
ssh -p 連接埠 root@主機

# 1. 安裝
uv tool install git+https://github.com/CXPhoenix/remote-inference-setup

# 2. 檢查主機是否符合條件（不會改動主機）；其他引擎加 --engine vllm 或 --engine basalt
risu preflight <host>

# 2b. 上一步顯示 llama-server 或 vllm 未通過時，先安裝它
risu prepare <host>                  # llama.cpp，約一分鐘
risu prepare <host> --engine vllm    # vLLM，要下載數 GB，需要幾分鐘

# 3a. 用主機上已下載的模型部署
risu deploy <host> --model-path /vault/models/your-model.gguf --name my-model

# 3b. 或從 Hugging Face 下載指定的模型再部署
risu deploy <host> --repo owner/repo --file model-Q4_K_M.gguf --name my-model

# 4. 在自己的電腦使用這個 API：開 tunnel（保持視窗開著）
risu tunnel <host>
```

其他引擎的部署指令：

```bash
# vLLM：模型是整個目錄；從 Hugging Face 下載時不給 --file
risu deploy <host> --engine vllm --model-path /vault/models/your-model-dir --name my-model
risu deploy <host> --engine vllm --repo owner/repo --name my-model

# Basalt：模型是 .basalt 檔
risu deploy <host> --engine basalt --model-path /vault/models/your-model.basalt --name my-model
risu deploy <host> --engine basalt --repo jesdga/Qwen4-35B-A3B-Basalt --file Qwen4-35B-A3B-NVFP4.basalt --name my-model
```

`deploy`、`switch` 與 `restart` 不顯示 API Key；完成時會給出取得它的 `risu key` 指令。開著 tunnel 時，Base URL 是 `http://127.0.0.1:18081/v1`，模型名稱是 `--name` 給的值（預設 `class-llm`）。

| 指令 | 作用 |
|---|---|
| `risu status <host>` | 顯示服務狀態 |
| `risu verify <host>` | 在遠端主機上用 API Key 實際送一次請求 |
| `risu key <host>` | 顯示 API Key（只有這個指令會印出它） |
| `risu switch <host> --model-path …` | 更換模型（換引擎時加 `--engine`） |
| `risu restart <host>`／`risu stop <host>` | 重新啟動／停止服務（模型、設定與金鑰都保留） |

注意事項：

- 用 Windows 的 Git Bash 時，先執行 `export MSYS_NO_PATHCONV=1`，否則 `--model-path /vault/...` 這類以 `/` 開頭的參數會被 Git Bash 改寫成 Windows 路徑。PowerShell 不受影響。
- 模型放在 `/vault` 或 `/team-vault` 這類網路儲存空間時，載入十幾 GB 的模型要等好幾分鐘。部署期間不要關掉視窗或中斷連線。
- Ubuntu 22.04 的主機（glibc 2.35）跑不動 llama.cpp 與 Basalt 的官方預先編譯版。`risu prepare` 與 Basalt 的部署會自動把 Ubuntu 24.04 的 glibc 與 libstdc++ 放到私有目錄給它們使用，不更動系統的函式庫。
- `risu prepare --from-source` 改成從原始碼建置 llama.cpp，需要主機已有 CUDA 編譯器 `nvcc`，約十幾分鐘。
- 一台主機同時只跑一種引擎。llama.cpp 與 vLLM 互換用 `risu switch <host> --engine … --model-path …`（兩者共用同一份部署設定，`deploy` 會拒絕換引擎）；與 Basalt 互換則先 `risu stop <host> --engine 原本的引擎`，再用新的 `--engine` 執行 `risu deploy`。主機上同時留有兩種部署時，`status`、`verify`、`key`、`stop` 要加 `--engine` 指定。
- RISU 只用 SSH 金鑰登入。有密碼保護的金鑰請先用 `ssh-add` 加入 ssh-agent。
- 受限或私人模型：先在自己的終端機設定環境變數 `HF_TOKEN` 再執行 `risu deploy`，它只在這一次傳到遠端。
- 下載大模型時請保持連線；中斷後重新執行相同的 `risu deploy` 會接續。
- Gateway 監聽遠端主機的 18081 連接埠（所有介面），沒有正確的 API Key 一律回 401。走 `risu tunnel` 時流量經 SSH 加密；若改用供應商的連接埠轉送直接連線，請確認它是 HTTPS。
- RISU 下載到遠端主機的這些檔案都釘住版本並比對 SHA-256：Caddy 2.11.9、預先編譯的 llama.cpp b12864、Basalt v0.10.0、CUDA 執行期函式庫、Ubuntu 24.04 的 glibc 與 libstdc++、patchelf。其他下載沒有由 RISU 比對：uv 的官方安裝程式（Basalt 與 vLLM，主機沒有 `uv` 時）、Python 套件（vLLM 與它的相依套件、下載模型用的 `huggingface_hub`、Basalt 的相依套件），以及 `--from-source` 用到的 llama.cpp 原始碼、CMake 與系統套件。
- 用完記得在 GPUtw 控制台停止執行個體，否則會持續計費。
- RISU 會驗證遠端主機的 host key，沒有提供略過的選項。請不要在 `~/.ssh/config` 停用 host key 驗證。經 `ProxyJump` 連線時，跳板主機的 host key 是否驗證由你的 ssh 設定決定。

## 開發

此專案採用 Claude Code 與 Codex 共用的開發流程。在這個目錄開啟開發助理後：

1. 在該工具執行 `setup-roles`，設定執行者與驗證者的 model 與 effort；未設定前，兩者沿用目前 session 的設定。
2. 視需要設定 CodeGraph 程式碼地圖，見 [docs/agents/codegraph.md](docs/agents/codegraph.md)。
3. 用 `grill-with-docs` 定義 Project Charter，確認產品服務誰、解決什麼問題，以及必須做到什麼，再建立 walking skeleton。

## 開始協作

| 操作 | Claude Code | Codex |
| --- | --- | --- |
| 設定執行者與驗證者 | `/setup-roles` | `$setup-roles` |
| 定義 Charter | `/grill-with-docs` | `$grill-with-docs` |
| 查看 skills | `/skills` | `/skills` |
| 審查變更 | `/code-review` | `$code-review` |

名稱與一句話描述已填入，產品需求仍需確認。日常操作、skills 更新、範本升降級與工具交接見[協作指南](docs/guide.md)；完整規則見 [AGENTS.md](AGENTS.md) 與[文件導覽](docs/README.md)。

Codex 專案設定需要本機信任。帳號、憑證與信任設定由各自環境管理；更新設定後，從新 session 確認 skills 清單。

## 驗證協作設定

需要 [uv](https://docs.astral.sh/uv/)，它會依專案設定自動取得 Python 3.14：

```bash
uv run python scripts/verify-project.py
```

此命令檢查 skills、來源資料與工具設定。產品自己的 build／test 命令在 walking skeleton 完成後補上。

每次 `git commit` 都使用專案的 `tw-emoji-commit`；PR 與 release 文案分別使用對應的 `tw-emoji-*` skill。

## 授權

本專案為開源軟體，採用 [MIT License](LICENSE)，涵蓋產品內容與沿用的 harness-agile 範本內容。隨附的第三方 skills、字型與品牌素材不在此限，各依[原有條款](THIRD_PARTY_NOTICES.md)授權並保留聲明。

Windows 的 Archify 自動開啟功能已停用；請手動開啟產物或預覽網址。詳見[停用範圍與驗證方式](docs/security/windows-opener.md)。
