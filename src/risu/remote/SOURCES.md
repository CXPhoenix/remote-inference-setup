# 遠端腳本的來源

依 [ADR-0007](../../../docs/adr/0007-bundled-remote-scripts.md)，在 Remote Host 上執行的腳本隨 RISU 套件發行。

| 檔案 | 來源 | 取得日期 | SHA-256 取得時（LF 行尾） | SHA-256 隨套件發行（LF 行尾） |
|---|---|---|---|---|
| `deploy_student_llama.sh` | <https://llm-classroom-lab.cxphoenix.chatgpt.site/downloads/deploy_student_llama.sh> | 2026-12-22 | `49ca519a9c352864a355ecce8a0a9c9db39f2d5848f0090d2f3b1a0d383684fd` | `64e1fdb5eda3dd277352c900c6a2858cbdf989252b44af120245e7daec2f3d27` |
| `prepare_linux_server.sh` | <https://llm-classroom-lab.cxphoenix.chatgpt.site/downloads/prepare_linux_server.sh> | 2026-12-22 | `6fb8820e382949316f2b0fde9d549d8c7f5244ea56c49a5c170ed6809a6c98b8` | `6fb8820e382949316f2b0fde9d549d8c7f5244ea56c49a5c170ed6809a6c98b8` |
| `prepare_llama_prebuilt.sh` | RISU 自行撰寫；llama.cpp、Ubuntu 24.04 套件與 patchelf 的版本與 SHA-256 釘在腳本開頭 | — | — | — |
| `prepare_vllm.sh` | RISU 自行撰寫；vLLM 與 transformers 的版本釘在腳本開頭 | — | — | — |
| `preflight.sh` | RISU 自行撰寫 | — | — | — |
| `deploy_basalt.sh` | RISU 自行撰寫；Caddyfile 的內容取自 `deploy_student_llama.sh`；Basalt 與 Caddy 的版本與 SHA-256 釘在腳本開頭 | — | — | — |

第三方腳本（來源是網址的兩列）記兩個雜湊：「取得時」是下載當下的內容，之後不改；「隨套件發行」是套件裡現在的檔案。兩者都以 LF 行尾計算。目前 `prepare_linux_server.sh` 與來源內容相同，只把行尾統一為 LF；`deploy_student_llama.sh` 修改了時間限制：載入、回覆與停止寬限的秒數可由環境變數指定，並新增 `limits` 動作，印出依環境變數與預設值算出的秒數。引擎的停止寬限只看 `RISU_ENGINE_GRACE_SECONDS`，不隨 `SHUTDOWN_GRACE_SECONDS` 調整；Gateway 的停止寬限在沒有指定時仍隨它加長。另外修改了 API Key 的處理（教師版的班級金鑰輸出不變）：單一 Key 的部署完成與錯誤訊息不顯示 Key，含外部值的訊息併成一行並遮蔽 Key；Key 檔接受前後有空白的任何英數、`-`、`_` 組合，llama.cpp 改讀去掉空白的副本，Key 改過時設定相同的 `deploy` 也重啟引擎；新增 `check-key` 動作，不能用或讀不到的 Key 檔在下載與更動服務之前就停下；`verify` 送出的錯誤 Key 是固定文字，只有 Gateway 另外收到由現行 Key 改成的一把。Hugging Face token 只交給下載模型的步驟與把它交下去的腳本，下載模型的程序一律以 `HF_TOKEN` 拿到它，安裝步驟與服務程序拿不到；訊息與下載函式庫的警告都遮蔽它。token 先移除 CR、LF 與頭尾空白，中間還有空白或控制字元就拒絕。vLLM 的內部金鑰檔在讀取時，權限寬於只有 root 能讀寫才收回。之後兩邊各自演進，修改腳本時更新「隨套件發行」欄。
