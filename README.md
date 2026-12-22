# RISU - Remote Inference Setup

![RISU：松鼠用筆電操作，尾巴化為發光的網路線，接上遠端的伺服器機櫃。](docs/assets/banner.jpg)

[![License: MIT](https://img.shields.io/github/license/CXPhoenix/remote-inference-setup)](LICENSE)
[![Status: planning](https://img.shields.io/badge/status-planning-orange)](AGENTS.md#project-charter)
[![Python 3.14+](https://img.shields.io/badge/Python-3.14%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/managed_with-uv-DE5FE9?logo=uv&logoColor=white)](https://docs.astral.sh/uv/)
[![harness-agile 0.6.0](https://img.shields.io/badge/harness--agile-0.6.0-476c63)](https://github.com/CXPhoenix/harness-agile)

透過網路（預設 SSH）在遠端機器上開啟與設定 inference service 的 Python 工具，提供 CLI、TUI 與 GUI。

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
