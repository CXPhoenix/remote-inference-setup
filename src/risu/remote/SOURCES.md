# 遠端腳本的來源

依 [ADR-0007](../../../docs/adr/0007-bundled-remote-scripts.md)，在 Remote Host 上執行的腳本隨 RISU 套件發行。

| 檔案 | 來源 | 取得日期 | SHA-256 取得時（LF 行尾） | SHA-256 隨套件發行（LF 行尾） |
|---|---|---|---|---|
| `deploy_student_llama.sh` | <https://llm-classroom-lab.cxphoenix.chatgpt.site/downloads/deploy_student_llama.sh> | 2026-12-22 | `49ca519a9c352864a355ecce8a0a9c9db39f2d5848f0090d2f3b1a0d383684fd` | `f8267fcabec240090260f055fd2cbf93659306d0dc21d56f28e443cef9c6b6c3` |
| `prepare_linux_server.sh` | <https://llm-classroom-lab.cxphoenix.chatgpt.site/downloads/prepare_linux_server.sh> | 2026-12-22 | `6fb8820e382949316f2b0fde9d549d8c7f5244ea56c49a5c170ed6809a6c98b8` | `6fb8820e382949316f2b0fde9d549d8c7f5244ea56c49a5c170ed6809a6c98b8` |
| `prepare_llama_prebuilt.sh` | RISU 自行撰寫；llama.cpp、Ubuntu 24.04 套件與 patchelf 的版本與 SHA-256 釘在腳本開頭 | — | — | — |
| `prepare_vllm.sh` | RISU 自行撰寫；vLLM 與 transformers 的版本釘在腳本開頭 | — | — | — |
| `preflight.sh` | RISU 自行撰寫 | — | — | — |
| `deploy_basalt.sh` | RISU 自行撰寫；Caddyfile 的內容取自 `deploy_student_llama.sh`；Basalt 與 Caddy 的版本與 SHA-256 釘在腳本開頭 | — | — | — |

第三方腳本（來源是網址的兩列）記兩個雜湊：「取得時」是下載當下的內容，之後不改；「隨套件發行」是套件裡現在的檔案。兩者都以 LF 行尾計算。目前 `prepare_linux_server.sh` 與來源內容相同，只把行尾統一為 LF；`deploy_student_llama.sh` 修改了時間限制：載入、回覆與停止寬限的秒數可由環境變數指定，並新增 `limits` 動作，印出依環境變數與預設值算出的秒數。引擎的停止寬限只看 `RISU_ENGINE_GRACE_SECONDS`，不隨 `SHUTDOWN_GRACE_SECONDS` 調整；Gateway 的停止寬限在沒有指定時仍隨它加長。Hugging Face token 只交給下載模型的步驟與把它交下去的腳本：腳本交接時的名稱可能是 `HF_TOKEN` 或 `HUGGING_FACE_HUB_TOKEN`，下載模型的程序一律是 `HF_TOKEN`，安裝步驟與服務程序拿不到。token 先移除 CR、LF 與頭尾空白；下載函式庫印出的下載站警告裡的 token 會遮掉。vLLM 的內部金鑰檔在讀取時，權限寬於只有 root 能讀寫才收回。之後兩邊各自演進，修改腳本時更新「隨套件發行」欄。
