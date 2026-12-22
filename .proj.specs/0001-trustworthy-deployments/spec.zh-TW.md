---
synced_from: spec.en.md
synced_from_sha: 1783c1038d28d78a5b08b7a78b8c24a4db01064f
---

# 部署結果可信，Key 不離開 Remote Host

> 這是 [spec.en.md](spec.en.md) 的中文翻譯，供使用者審閱。兩者不一致時以英文版為準。

- **Epic：** `0001-trustworthy-deployments`
- **發行版本：** RISU v0.2.0
- **對照表：** [traceability.md](traceability.md)。對照表決定有哪些情況；下面的驗收條件說明每種情況如何判定。

用語依照 [GLOSSARY.md](../../GLOSSARY.md)。

## 要解決的問題

老師用 RISU 讓全班共用一個模型 API。要做到這件事，有三點必須成立，v0.2.0 保證這三點：

- **RISU 回報的就是實際在跑的。** 部署中斷或換模型之後，Operator 需要知道現在提供服務的是哪個模型；「完成」必須代表跑的是指定的那一個。
- **變更失敗不會讓課上不下去。** 新模型啟動不了時，班級應該能用回舊模型，不需要 Operator 手動修理 Remote Host。
- **機密只到該去的地方。** API Key 何時出現在螢幕上由 Operator 決定；Hugging Face token 只用於一次下載。

## 解決方式

`risu deploy` 和 `risu switch` 只有在 Remote Host 證實指定的模型已載入、Gateway 也會檢查 Key 之後，才回報成功。在那之前，紀錄上的 Deployment 仍是先前那一個。變更失敗或連線中斷時，Remote Host 會回到先前狀態，RISU 也會說明。`risu status` 會告訴 Operator 實際在跑什麼，即使操作正在進行；`risu stop` 永遠優先。

`risu key` 負責 Export：它是唯一會顯示 API Key 的指令。Hugging Face token 只會到達下載模型的那個步驟。

## 定義

以下用語在這份 spec 和對照表中只有一種意思。

詞彙表有兩個詞條比這份 spec 窄，會在 spec 被接受後放寬：和 Inference Engine 溝通的除了 Gateway，還有 RISU 自己的檢查；Verify 也會檢查 Deployment 提供的內容是否與紀錄相符。

- **引擎類別（Engine family）**：*classic*（llama.cpp 和 vLLM，共用一份已儲存的設定）或 *Basalt*。
- **服務（Services）**：一個 Deployment 的 Inference Engine 和 Gateway，包含它們的子程序，以及 RISU 為了監管它們而啟動的程序。
- **已儲存的設定（Saved settings）**：Remote Host 上對「最近一次通過所有檢查的 Deployment」的紀錄：Inference Engine 及其執行檔、模型、API 模型名稱、context、parallel slots、連接埠。Basalt 沒有 parallel slots，和 v0.1.0 一樣會忽略 `--parallel`，所以這一項在 Basalt 永遠不算差異。執行檔會記錄下來，但不是 Operator 指定的項目，所以也永遠不算差異。
- **Deployment 的檔案（Files of the Deployment）**：已儲存的設定、組態檔、Key 檔、模型，以及程序和操作的紀錄。RISU 上傳或解開的腳本、lock 檔和 log 不算在內。
- **相同模型（Same model）**：依模型的來源判斷。
  - **來自 Hugging Face**：repository 和檔案與已儲存的相同，而且指定的 revision 是已儲存的指定 revision 或已儲存的 commit（`deploy`），或目前指向已儲存的 commit（`switch`）。
  - **來自 Remote Host 上的路徑**：路徑在跟隨連結之後指到已儲存的位置，而且模型完好。
  - 不同來源的模型永遠不算相同。v0.1.0 的紀錄缺少上述某項事實時，`deploy` 比對現有的項目，並說明哪些無法比對；`switch` 則視為不同的模型。
- **設定相同（Equal settings）**：模型相同，而且其他每一項有指定的設定都等於已儲存的值。
- **完好（Intact）**：用來形容已儲存的模型和執行檔：它們存在，而且模型的大小和修改時間與載入時記錄的相同；如果是目錄，則看其中組態檔、tokenizer 和權重檔的大小和修改時間。v0.1.0 的紀錄缺少這些資料時，存在即可。
- **操作（Operation）**：在 Remote Host 上執行一次 `deploy`、`switch`、`restart` 或 `stop`。
- **先前狀態（Earlier state）**：操作開始當下已儲存的設定，以及各服務是否在執行。沒有已儲存設定的 Remote Host，先前狀態就是「沒有 Deployment」。在未完成的操作之後，先前狀態是那次操作開始時記下的先前狀態，但依 AC-27 保留的服務算是執行中。
- **RISU 程序（RISU process）**：Remote Host 的紀錄顯示由 RISU 啟動的程序，以 process id、啟動時間和程式比對；或以 root 執行，並帶有 RISU 給每個所啟動服務的標記的程序，子程序會繼承這個標記。v0.1.0 的 Basalt 紀錄只有 process id，這時改為比對 process id、程式，以及程序參數中 RISU 自己的組態檔路徑。其他都是**外來程序（foreign process）**。
- **殘留服務（Leftover services）**：某個引擎類別沒有已儲存的設定，卻仍有該類別的 RISU 程序存在，而且當時沒有任何執行中或未完成的操作。
- **未完成的操作（Unfinished operation）**：在到達這份 spec 描述的結束狀態之前，被強制終止或因 Remote Host 重新啟動而中斷的操作。
- **可用的 Key 檔（Usable key file）**：內容是一行由英文字母、數字、`-` 和 `_` 組成的文字。檔案不存在、是空的或是其他內容，都是**不可用（unusable）**。
- **檢查（Checks）**：
  1. **程序檢查**，每個連接埠各做一次：在該連接埠上監聽的是預期的 RISU 程序，不是外來程序。
  2. **模型檢查**：Inference Engine 回報載入已完成，並回報它提供的模型檔案或目錄，以及 API 模型名稱，兩者都等於預期的設定。它的 RISU 程序啟動時使用的 context，以及 llama.cpp 和 vLLM 的 parallel slots，也都等於預期值。引擎會把這兩個值取整數或平分，所以不比對引擎回報的數字。
  3. **Key 檢查**：在模型清單和聊天兩個路徑上，Gateway 對沒有 Key 和 Key 錯誤的請求都回 401；對帶有效 Key 的模型清單請求回 200，對 API 以外的路徑回 404；Inference Engine 自己的連接埠會拒絕 Key 錯誤的聊天請求。
  4. **回覆檢查**：帶有效 Key 的聊天請求在 300 秒內得到內容不是空的訊息，不能只有推理文字。請求允許 512 個 token，並在 Inference Engine 有提供時要求不做推理。如果只得到推理文字，失敗訊息會說明。
- **回覆檢查送到哪裡**：操作正在啟動服務時，在 Gateway 啟動之前直接送給 Inference Engine，這樣 Key Holder 的請求就不會拖慢它。服務已在執行時，則經過 Gateway。
- **沒有回應（No answer）**：在模型檢查或 Key 檢查中，預期的程序有監聽連接埠，但請求在 30 秒內沒有得到 HTTP 回應。操作正在啟動服務時，RISU 會持續重問直到載入完成，上限依 AC-21；之後仍沒有回應就算檢查失敗。服務已在執行時則照實回報「沒有回應」，因為忙碌的服務不等於壞掉的服務。
- **開放的 Gateway（Open Gateway）**：RISU 的 Gateway 對沒有 Key 或 Key 錯誤的請求，回了 401 以外的任何 HTTP 狀態碼。沒有回應不算開放的 Gateway。

## 使用者故事

1. 身為 Operator，我希望 `deploy` 和 `switch` 只有在指定的模型已載入並能回答時才成功，這樣我在全班面前可以相信結果。
2. 身為 Operator，我希望重跑相同的 `deploy` 不會干擾正常的服務，這樣重跑永遠是安全的。
3. 身為 Operator，我希望設定與現有 Deployment 不同時 `deploy` 會拒絕，並告訴我該用的 `switch` 指令，這樣我不會不小心換掉模型。
4. 身為 Operator，我希望除非我另外指定，`switch` 會保留 API 模型名稱，這樣 Key Holder 的程式可以繼續使用。
5. 身為 Operator，我希望變更失敗時舊模型會回來，這樣課可以繼續上。
6. 身為 Operator，我希望舊模型也回不來時能清楚看到兩個錯誤，這樣我知道現在沒有服務，也知道原因。
7. 身為 Operator，我希望按下 Ctrl+C 或斷線時 Remote Host 會回到先前狀態，這樣不會留下半套 Deployment。
8. 身為 Operator，我希望操作進行中也能執行 `risu stop`，這樣我隨時可以關閉服務。
9. 身為 Operator，我希望 `risu status` 說出實際在跑什麼，這樣我可以決定下一步。
10. 身為 Operator，我希望 Remote Host 重新啟動後 RISU 能恢復，這樣我不必手動刪除上面的檔案。
11. 身為 Operator，我希望有其他程式或另一個 Deployment 擋住時 RISU 會拒絕並指出是誰，這樣我可以處理。
12. 身為 Operator，我希望只有執行 `risu key` 時才顯示 API Key，這樣投影螢幕時不會外洩。
13. 身為 Operator，我希望 Key 檔遺失時 RISU 會補一把新的並警告我，這樣我可以發出新 Key 繼續上課。
14. 身為 Key Holder，我希望重跑、換模型、重新啟動和變更失敗之後，我的 API Key 仍然有效，這樣我的程式只要設定一次。
15. 身為 Operator，我希望 Hugging Face token 只用於下載，這樣它不會留在租來的機器上。
16. 身為 Operator，我希望 Remote Host 傳來的文字不會影響我的終端機，這樣我可以連到不完全信任的機器。
17. 身為已有 v0.1.0 Deployment 的 Operator，我希望 v0.2.0 能接手，這樣升級時不必重來。
18. 身為維護者，我希望三種 Inference Engine 的主要流程都透過真正的 CLI 測試，其他保證則在下面指定的 seam 測試，這樣以後的修改不會在沒人發現的情況下破壞它們。

## 驗收條件

「每一種 Inference Engine」指 llama.cpp、vLLM 和 Basalt，三者要分別證明。Exit status 維持 v0.1.0 的意思：0 是完成；1 是 Remote Host 回報失敗；2 是在本機就被拒絕，或無法取得結果。編號永久不變，不代表閱讀順序。

### `deploy` 與 `switch`

- **AC-01** 對每一種 Inference Engine，首次 `deploy` 以 0 結束，若且唯若四項檢查都以指定的設定通過，而且設定隨後已儲存。首次 `deploy` 沒有指定模型時以 1 結束，不做任何變更。
- **AC-02** 首次 `deploy` 沒有給 `--name` 時，API 模型名稱是 `class-llm`。`deploy` 和 `switch` 的完成訊息會寫出 API 模型名稱。
- **AC-03** 對通過程序、模型和 Key 檢查，而且服務程序符合 AC-49 的 Deployment，以相同設定執行 `deploy` 時，在回覆檢查之後以 0 結束，兩個服務繼續執行，process id 不變。沒有給的選項算相同，但 `--engine` 例外，它和 v0.1.0 一樣預設為 llama.cpp。即使模型 repository 中指定的 branch 已移動，也不下載任何東西。
- **AC-04** 以相同設定執行 `deploy`，不符合 AC-05 的任何情況，但模型或 Key 檢查沒有回應，或回覆檢查失敗時，以 1 結束，說明服務保持執行，兩個 process id 都不變。
- **AC-05** 以相同設定執行 `deploy` 時，有下列任一情況就重新啟動服務並說明原因：某個服務沒有在執行，或它的程序沒有監聽自己的連接埠；模型檢查或 Key 檢查失敗，而且原因不是沒有回應或開放的 Gateway（AC-19）；某個服務程序不符合 AC-49。之後依 AC-01 結束，失敗時依 AC-13、AC-15 或 AC-16。
- **AC-06** 執行 `deploy` 時，如果指定的模型或其他任何指定的設定，和同一引擎類別已儲存的設定不同，就以 1 結束，不變更 Deployment 的任何服務或檔案，並列出每項差異的已儲存值和指定值。
  - 它會印出能完成這項變更的 `risu switch` 指令，包含連線選項、`--engine`、模型選項和有變的設定；如果有服務在執行，而且已儲存的模型或執行檔不完好，前面加上 `risu stop`。
  - 如果差異不包含模型，指令會以 `--revision` 指定已儲存的 commit；沒有儲存 commit 時，則以 `--model-path` 指定當初指定模型時的路徑。
  - 如果引擎不同又沒有給模型，就不印指令，並說明要用 `--engine` 指定已儲存的引擎，或為另一個引擎指定模型。
- **AC-64** 在印出的 `risu switch` 或 `risu stop` 指令中，含有 ASCII 英文字母、數字和 `._/:@+=-` 以外字元的值會用單引號括住，讓指令在 PowerShell 和 POSIX shell 都能使用。如果來自 Remote Host 的值含有這個範圍以外的任何字元，或 Operator 給的值含有直引號或彎引號，RISU 就不印指令，改用文字描述這項變更。
- **AC-07** 對每一種 Inference Engine，用 `switch` 換成另一個模型或其他設定時，以 0 結束，若且唯若四項檢查都以指定的設定通過，而且這些設定隨後已儲存。它使用目前安裝的執行檔。`--engine` 和 v0.1.0 一樣預設為 llama.cpp。
- **AC-08** 在 llama.cpp 和 vLLM 之間 `switch` 符合 AC-07；失敗時符合 AC-13、AC-15 或 AC-16。
- **AC-09** `switch` 沒有給 `--name`、`--context` 或 `--parallel` 時，各自保留已儲存的值。如果指定了已儲存的 repository 和檔案但沒有給 `--revision`，就使用已儲存的指定 revision。如果指定的 revision 就是已儲存的 commit 本身，則保留已儲存的指定 revision；如果是同一個 commit 的另一個名稱，則儲存新名稱，不重新啟動。給了 `--revision` 但沒有給 `--repo` 時，在本機拒絕。
- **AC-10** 以相同設定執行 `switch` 時，行為和 AC-03 到 AC-05 的 `deploy` 相同。如果已儲存的模型或執行檔不完好，設定就永遠不算相同：`switch` 會重新取得模型，並使用目前安裝的執行檔。
- **AC-11** `switch` 停止或啟動任何服務之前，已經下載新模型、檢查新設定、驗證新的 Gateway 組態檔、檢查兩個連接埠；如果有服務在執行，也已確認已儲存的模型和執行檔完好。任何一項失敗，`switch` 就以 1 結束，原本在執行的每個服務都保持同一個 process id。如果已儲存的模型或執行檔不完好，訊息會說明並列出 AC-59 的指令。
- **AC-12** 從同一個 repository 下載同一個檔案的另一個 revision 時，使用中的檔案在磁碟上保持不變，下載期間和 `switch` 成功之後都是如此。
- **AC-58** 對指令所作用的引擎類別：沒有已儲存設定時的 `switch`、`restart` 和 `verify`，以及沒有已儲存設定、殘留服務、執行中或未完成操作時的 `stop`，都以 1 結束並回報「沒有 Deployment」（no Deployment），不做任何變更。如果有殘留服務，訊息會寫出 `risu stop`。如果另一個引擎類別有 Deployment，訊息會說明，並寫出能指定到它的 `--engine` 選項。
- **AC-59** `restart` 停止執行中的服務，用已儲存的執行檔啟動已儲存的模型，並以 0 結束，若且唯若四項檢查都以已儲存的設定通過。在停止或啟動服務之前，它已確認已儲存的模型和執行檔完好，並驗證過 Gateway 組態檔。這一步失敗時以 1 結束，原本在執行的每個服務都保持同一個 process id；如果模型或執行檔不完好，訊息會寫出 `risu switch`，有服務在執行時前面加上 `risu stop`，缺少 llama.cpp 或 vLLM 執行檔時，最前面還要加上 `risu prepare`。AC-05 情況下的 `deploy` 也一樣。

### 失敗與回到先前狀態

- **AC-13** 對每一種 Inference Engine，如果先前狀態中兩個服務都在執行，而 `deploy` 或 `switch` 在停止或啟動某個服務之後失敗，Remote Host 會回到先前狀態：已儲存的設定不變、先前的模型通過四項檢查、API Key 不變（AC-45 的情況除外）、已下載的檔案保留。指令以 1 結束，說明原因，並說明先前的模型已回來。
- **AC-14** 首次 `deploy` 失敗時，它啟動的服務都不在執行，沒有已儲存的設定，已下載的檔案和 API Key 保留。下一次 `deploy` 可以使用不同的模型。
- **AC-15** `switch` 失敗，或以相同設定執行的 `deploy` 失敗，而先前狀態中兩個服務都已停止時，它們保持停止，已儲存的設定不變。訊息會寫出 `risu restart`；如果已儲存的模型或執行檔不完好，則列出 AC-59 的指令。
- **AC-16** `switch`，或以相同設定執行的 `deploy`，在停止或啟動某個服務之後失敗，而先前狀態中只有一個服務在執行時，RISU 會依 AC-13 的方式啟動已儲存的模型一次。
- **AC-17** 回到先前狀態只嘗試一次，使用已儲存的執行檔。如果先前的模型這時沒有通過程序、模型或 Key 檢查，就停止所有服務，保留已儲存的設定和 API Key；指令以 1 結束，並同時顯示原本的錯誤和退回時的錯誤。
- **AC-18** 退回先前狀態時，如果先前的模型通過程序、模型和 Key 檢查，只有回覆檢查失敗，服務會繼續執行；指令以 1 結束，顯示原本的錯誤，並警告回覆檢查的問題。
- **AC-19** `deploy`、`switch` 或 `restart` 在變更之前或之後，發現自己的 Deployment 有開放的 Gateway 時，會停止該 Deployment 的所有服務，不回到先前的模型，保留已儲存的設定，並以 1 結束、說明這個原因。除了 AC-67 的拒絕之外，這一條優先於 AC-03 到 AC-05、AC-11、AC-27 和 AC-59，而且會在任何下載之前先檢查 Gateway 是否開放。
- **AC-20** `restart` 在停止或啟動某個服務之後失敗時，會停止它啟動的所有服務，保留已儲存的設定和 API Key，並以 1 結束、說明原因。它不會再試一次。如果只有回覆檢查失敗，服務會繼續執行，指令以 1 結束並附上警告。
- **AC-21** 模型在上限內沒有載入完成就算失敗：llama.cpp 和 vLLM 是 15 分鐘，Basalt 是 30 分鐘。回到先前的模型另有一段同樣長的上限。

### 中斷

- **AC-22** 執行中的 `deploy` 或 `switch` 在四項檢查全部通過之前，它的 SSH session 在 Remote Host 上結束時，不論是因為 Ctrl+C、關閉視窗或斷線，60 秒內所有下載或安裝步驟都已結束。
  - 如果還沒有停止或啟動任何服務，原本在執行的每個服務都保持同一個 process id。
  - 否則，會在同樣的 60 秒內開始回到先前狀態；正在停止的服務仍有 AC-30 的寬限期；操作最後的狀態與 AC-13 到 AC-19 描述的失敗相同。
  - 退回的過程不需要 SSH session 就能完成，之後除了服務以外不留下任何 RISU 程序。
  - 每個階段都適用：安裝工具、下載、停止舊服務、載入引擎、啟動 Gateway 和檢查。
- **AC-23** 四項檢查全部通過之後，不論 Operator 是否仍在連線，新的 Deployment 都會保留，設定也會儲存。如果設定無法儲存，操作就算失敗（AC-13 到 AC-16）。
- **AC-24** 執行中的 `restart` 的 SSH session 結束時，`restart` 會繼續執行到正常結束：已儲存的模型在執行，或符合 AC-20。
- **AC-25** 操作進行中失去連線時，RISU 以 2 結束，說明結果未知，並請 Operator 執行 `risu status`。它不會說無法連到 Remote Host。`prepare` 期間失去連線或按下 Ctrl+C 時，以 2 結束，並說明等一分鐘後再執行一次 `risu prepare`；`status`、`verify`、`key` 或 `preflight` 期間則以 2 結束，並說明沒有做任何變更。任何訊息都不會保證中斷的 `deploy`、`switch` 或 `prepare` 會自行繼續。
- **AC-66** 執行中的 `prepare` 的 SSH session 結束時，60 秒內它的工作會結束，其他指令也不再因為它而被拒絕。
- **AC-26** 在 `deploy` 或 `switch` 期間按下 Ctrl+C 時，RISU 以 2 結束，並說明：尚未完成的變更會在 Remote Host 上復原，所需時間可能和載入先前的模型一樣長，以及請執行 `risu status`。
- **AC-27** `status` 會回報未完成的操作。
  - 下一次 `deploy` 或 `stop`，或有已儲存設定時的 `switch` 或 `restart`，會復原未完成操作暫時替換的系統檔，並移除它啟動的程序。
  - `stop` 會立刻移除；其他指令則在自己的準備完成之後、停止或啟動服務之前才移除，所以依 AC-67 被拒絕，或在 AC-11、AC-59 失敗的指令，不會移除任何東西。
  - 以已儲存的設定通過程序、模型和 Key 檢查的服務會保留。`verify` 和 `key` 依已儲存的設定運作。
- **AC-28** `deploy` 或 `switch` 在安裝自己的工具或下載模型時被中斷後，相同的指令不需要手動清理就能完成，不重新下載已經完整的檔案，並會接續下載到一半的模型檔，不從頭開始。
- **AC-60** 執行中的 `stop` 的 SSH session 結束時，`stop` 會繼續執行到正常結束。在 `restart` 或 `stop` 期間按下 Ctrl+C 時，RISU 以 2 結束，說明操作會在 Remote Host 上繼續，並寫出 `risu status`。

### 停止與同時執行的指令

- **AC-29** `stop` 停止 Deployment 的所有服務，只有在它們的程序全部消失，而且兩個連接埠都不再被它們占用時才以 0 結束，並保留模型、已儲存的設定和 API Key。再執行一次也以 0 結束。
- **AC-30** 服務程序在寬限期內（llama.cpp 和 vLLM 45 秒、Basalt 60 秒、Gateway 45 秒）沒有依要求結束時，會連同子程序一起強制結束。如果 10 秒後仍有程序存在，不論是哪個指令，都不再啟動任何服務，也不回到先前狀態，以 1 結束並指出該程序。
- **AC-31** 在同一引擎類別的 `deploy`、`switch` 或 `restart` 執行期間（包括回到先前狀態期間）執行 `stop`，最後所有服務都已停止，已儲存的設定是那次操作之前的內容。
  - `stop` 會在 180 秒內結束。它以 0 結束之後，被中斷的操作不再啟動任何服務，在 60 秒內結束，以 1 結束並說明是被 `risu stop` 停止。
  - 如果該操作已經儲存它的設定，這些設定會保留，操作也可以用 0 結束。
  - 在另一個 `stop` 執行期間執行 `stop`，依 AC-29 和 AC-30 結束。`stop` 永遠不影響另一個引擎類別的操作。
- **AC-32** 沒有已儲存的設定時，`stop` 會停止殘留服務，或未完成操作留下的程序，並以 0 結束。
- **AC-33** 任一引擎類別有 `deploy`、`switch`、`restart`、`stop` 或 `prepare` 在執行時，`deploy`、`switch`、`restart`、`verify`、`key` 和 `prepare` 都以 1 結束，不做任何變更，並指出正在執行什麼、何時開始。
  - `preflight` 和 `tunnel` 仍可使用。
  - 由 v0.1.0 啟動、而且仍持有 v0.1.0 的 lock 的操作在執行時，上述指令同樣會被拒絕，這時連 `stop` 也會被拒絕。
  - 執行中的 `status`、`verify` 或 `key` 不會擋住任何指令。
  - 如果 Remote Host 沒有辦法做到這項限制，會被拒絕的那些指令就完全不執行，並說明缺少什麼。
- **AC-65** 時間上重疊的指令永遠不會執行到彼此不完整或被替換的腳本：每次執行都只使用自己 RISU 版本的腳本。
- **AC-61** 在 `prepare` 執行期間執行 `stop`，會依 AC-29 停止 Deployment 的服務，並讓 `prepare` 繼續執行。

### 狀態、Verify 與紀錄

- **AC-34** `status` 能判斷狀態時以 0 結束，並只印出下列結論中第一個符合的：
  1. *操作進行中*（operation in progress）
  2. *有未完成的操作*（unfinished operation）
  3. *有殘留服務*（leftover services）
  4. *已停止*（stopped）：兩個服務都沒有在執行
  5. *部分執行*（partly running）：只有一個服務在執行，或某個服務沒有監聽自己的連接埠
  6. *沒有回應*（not answering）：模型或 Key 檢查沒有回應
  7. *執行中的模型或設定與已儲存的不同*（running a different model or settings than saved）
  8. *Key 檢查失敗*（key check failed）：也包括 Key 檔不可用，使前面的檢查無法進行
  9. *執行中*（running）：程序、模型和 Key 檢查都通過

  沒有已儲存的設定、殘留服務、執行中或未完成的操作時，以 1 結束並回報「沒有 Deployment」；無法判斷狀態時，以 1 結束並說明原因。
- **AC-35** `status` 顯示已儲存的模型；Inference Engine 在執行而且可以詢問時，也顯示它載入的模型，否則說明為何未知。它會指出占用連接埠的外來程序，並在 Key 檔不可用時說明。不論結論是什麼，只要發現開放的 Gateway，都會說明並寫出 `risu stop`。其他情況則寫出下一步要執行的指令：
  - 殘留服務：`risu stop`。
  - 未完成的操作：如果那次操作是 stop，或沒有已儲存的設定，用 `risu stop`；否則用 `risu restart`。
  - 部分執行、模型或設定不同、Key 檢查失敗：`risu restart`。
  - 沒有回應：先再執行一次 `risu status`，因為服務可能忙碌；如果一直如此，用 `risu restart`。
  - 原本要寫 `risu restart`，但已儲存的模型或執行檔不完好時，改為列出 AC-59 的指令。
- **AC-63** `status` 會顯示最近一次已不在執行的 `deploy`、`switch` 或 `restart`，以及在它之後結束的 `stop`，沒有 Deployment 時也一樣。內容包括：是哪個操作、針對哪個模型、何時結束、失敗時的原因（包括退回失敗的錯誤），以及它是否換了 API Key，使先前的 Key 全部失效。
  - 結果是下列第一個符合的：被 `risu stop` 停止；未完成；已完成；沒有動到任何服務；已回到先前的模型；只有回覆檢查失敗，仍保持執行；沒有可用的服務。
  - 依 AC-67 被拒絕的指令不改變這份紀錄。沒有紀錄時，例如剛從 v0.1.0 升級，會說明沒有紀錄。
- **AC-36** `status` 在操作進行中也能使用，並且不建立、變更或刪除 Deployment 的任何檔案。
- **AC-37** `verify` 以 0 結束，若且唯若四項檢查都以已儲存的設定通過；否則以 1 結束並指出失敗的檢查。它永遠不變更服務。發現開放的 Gateway 時寫出 `risu stop`；Key 檔不可用時寫出 `risu restart`。
- **AC-38** 紀錄中的 process id 現在屬於另一個程序時，所有指令都視為「沒有在執行」。RISU 永遠不會對那個程序發出 signal，也不需要手動清理。
- **AC-39** `deploy`、`switch` 或 `restart` 變更任何東西之前，如果任一連接埠上有外來程序，就以 1 結束，指出連接埠、process id 和程式，或說明 Remote Host 沒有提供這些資訊。服務和已儲存的設定不變；如果 Deployment 自己的 Gateway 在執行，訊息會寫出 `risu stop`。`verify` 也以同樣方式以 1 結束。`stop` 仍會停止 Deployment 自己的服務。
- **AC-67** 拒絕優先於其他所有條件，並依下列順序檢查，由第一個符合的決定訊息：
  1. 另一個指令正在執行（AC-33）
  2. 需要 `--engine`（AC-62）
  3. 已儲存的設定無法讀取（AC-68）
  4. 沒有 Deployment（AC-58）
  5. 另一個引擎類別的服務（AC-40）
  6. 外來程序（AC-39）
  7. 首次 `deploy` 沒有指定模型（AC-01）
  8. 設定不同（AC-06）
- **AC-68** 已儲存的設定存在但無法讀取時，`deploy`、`switch`、`restart`、`verify` 和 `key` 以 1 結束，說明情況，指出是哪個檔案，說明移走它就可以進行首次 `deploy`，並且不做任何變更；`status` 以 1 結束並說明；`stop` 仍會停止 RISU 程序。
- **AC-40** 另一個引擎類別的服務在執行時，`deploy`、`switch` 和 `restart` 以 1 結束，不做任何變更，並印出能停止那些服務的 `risu stop` 指令。
- **AC-41** `deploy` 會先停止自己引擎類別的殘留服務，再依首次 `deploy` 進行。
- **AC-62** 兩個引擎類別都有已儲存的設定、殘留服務，或執行中或未完成的操作時，沒有給 `--engine` 的 `status`、`verify`、`restart`、`stop` 和 `key` 以 1 結束，並說明需要 `--engine`；給了之後只對該類別作用。只有一個類別有上述任何一項時，就對它作用。

### Key、token 與終端機

- **AC-42** 除了 `key` 以外，所有指令的輸出，不論成功或失敗，都不含 API Key，也不含 Gateway 和 Inference Engine 之間使用的 key。`deploy` 和 `switch` 的完成訊息會寫出 `risu key`。
- **AC-43** 有已儲存的設定和可用的 Key 檔時，`risu key` 在 stdout 只印出 API Key，並以 0 結束。沒有已儲存的設定時，不論有沒有給 `--engine`，都以 1 結束並回報「沒有 Deployment」。
- **AC-44** 對每一種 Inference Engine，只要 Key 檔可用，下列動作前後的 API Key 每個 byte 都相同：首次 `deploy`、再次 `deploy`、`switch`、失敗的 `switch`、`restart`、`stop` 之後 `restart`，以及中斷的 `deploy` 或 `switch`。
- **AC-45** Key 檔不可用時，首次 `deploy` 會建立新的 Key。
  - 有已儲存的設定時，以相同設定執行的 `deploy`，以及 `switch` 和 `restart` 也會建立新的 Key，用它啟動服務，並警告先前發出的 Key 全部失效、可用 `risu key` 顯示新的 Key。
  - 任何情況下，不可用但不是空的檔案都會改名保留。`risu key` 以 1 結束並寫出 `risu restart`。
  - 新的 Key 只在執行中的服務停止之後才儲存，所以依 AC-11 結束的 `switch` 不會動到 Key 檔。如果 `switch` 在之後才失敗，先前的模型會使用新的 Key 回來。
- **AC-46** 在任何 RISU 指令執行期間，以及服務執行期間，Remote Host 上沒有任何程序的命令列參數含有 API Key，或 Gateway 和 Inference Engine 之間使用的 key。
- **AC-47** 每次送出帶有 API Key，或帶有 Gateway 和 Inference Engine 之間 key 的請求前一刻，RISU 都已對接收的連接埠做過程序檢查，而且通過。
- **AC-48** RISU 自己送往 Remote Host loopback 位址的請求會直接送達，不受環境或使用者組態檔中任何 proxy 設定影響。
- **AC-49** `HF_TOKEN` 只存在於下載模型的步驟，以及把它交給該步驟的 RISU 程序的環境中。服務程序和安裝步驟都沒有它。它不會出現在任何程序的命令列參數或任何輸出中，RISU 也不會把它寫入 Remote Host 上的任何檔案。
- **AC-50** RISU 印出的所有來自 Remote Host 的文字，不論在 stdout 或 stderr，也不論哪條路徑（包括錯誤），都會移除 C0、C1 控制字元和 DEL，只保留換行、歸位和 tab。RISU 把來自 Remote Host 的單一值（路徑、模型名稱或程式名稱）放進自己的一行文字或指令時，這三種字元和不可見的 Unicode 格式字元（類別 Cf）也會移除。

### 升級、測試與發行

- **AC-51** 在有正常 v0.1.0 Deployment 的 Remote Host 上，對每一種 Inference Engine，v0.2.0 的 `status`、`verify`、`key`、`restart`、`switch`、`stop`，以及以相同選項執行的 `deploy`，都符合各自的條件，不需要手動步驟，API Key 也不變。`deploy` 可以重新啟動服務一次。無法從 v0.1.0 的程序或紀錄讀到的事實不列入檢查，`status` 會說明。
- **AC-52** 在 v0.1.0 Deployment 的執行中模型與已儲存設定不同的 Remote Host 上，`status` 會回報差異，`risu restart` 結束時已儲存的模型在執行，或符合 AC-20。
- **AC-53** 預設的測試會透過安裝好的 `risu` 指令，對 sshd container 測試每一種 Inference Engine 的：首次 deploy、再次相同的 deploy、中斷後的 deploy、成功的 switch、失敗後退回的 switch、restart 和 stop，並在每一步之後確認 API Key 不變。
- **AC-54** 專案的 coverage 指令會計入在 `risu` 子程序中執行的 Python 程式碼；報告中 CLI 模組和部署核心模組都不是 0%。
- **AC-55** 隨附第三方腳本的紀錄為每一份保存取得時的 hash 和出貨時的 hash；任何出貨腳本與紀錄的 hash 不同時，會有測試失敗。
- **AC-56** 在最後一張 ticket merge 之後、建立 v0.2.0 tag 之前，在使用者指定並核准的租用 RTX 5090 Remote Host 上，每種 Inference Engine 用兩個真實模型：首次 deploy、再次相同的 deploy、switch、失敗後退回的 switch、restart 和 stop，三種引擎都通過。
- **AC-57** v0.2.0 以 Git tag 發行。
  - README 的安裝步驟使用該 tag，不再說 `deploy` 會印出 Key，並依 AC-22 和 AC-25 描述中斷。
  - 遠端腳本的訊息都不提到更早的 RISU 版本。
  - Release note 說明：Key 不再印出；Basalt 的 `deploy` 會拒絕不同的設定；`switch` 會保留模型名稱；v0.1.0 使用者應執行一次 `risu restart`，如果 `risu status` 回報差異就照它寫的指令做，並且不要再對同一台 Remote Host 使用 v0.1.0。

## 實作決定

- **成功只有一種判斷標準。** 四項檢查對每個引擎類別只定義一次，由 `deploy`、`switch`、`restart`、`verify`、回到先前狀態和 `status`（略過回覆檢查）共用。單憑 API 模型名稱永遠不能識別模型。
- **從哪裡讀取已載入的模型。** 每一種支援的 Inference Engine 都能透過 loopback，向持有有效 key 的呼叫者回報已載入模型的路徑：llama.cpp 和 Basalt 透過 properties endpoint，vLLM 透過模型清單。這是依據固定版本的原始碼，並由 AC-56 在真實主機上確認。Context 和 parallel slots 從啟動的程序讀取：看它的參數；Basalt 則看啟動時使用的組態檔。每次啟動都有自己的組態檔，之後不再改寫。同一個下載檔的不同 revision 永遠不共用路徑。
- **變更的順序。** 第一步先記錄操作和先前狀態，早於任何安裝或下載。在舊服務執行期間，準備並檢查所有可以先檢查的項目。接著停止舊服務；啟動 Inference Engine；做它的程序、模型和回覆檢查；啟動 Gateway；做它的程序檢查和 Key 檢查；儲存設定；記錄結果。在退回和 `restart` 中，回覆檢查失敗不會結束這個流程。在那之前，新組態檔寫在目前組態檔旁邊。
- **退回不依賴 Operator。** 退回從已儲存的設定進行，依它們重新產生組態檔，不需要 SSH session 提供任何東西。SSH session 結束後它會再執行幾分鐘，然後結束，所以沒有常駐程式，這方面仍符合 [ADR-0006](../../docs/adr/0006-agentless-remote-execution.md)。
- **已知與 ADR-0006 不同之處。** 該 ADR 要求長時間操作不因斷線而中止，能自行繼續。這個 epic 刻意不做到：被中斷的變更會退回先前狀態，被中斷的 `prepare` 會直接結束。該 ADR 的另一項要求「重跑會接續」，在 `deploy` 和 `switch` 由 AC-28 滿足。這個決定和重新考慮的條件寫在 [OPEN-QUESTIONS.md](../OPEN-QUESTIONS.md) 的「Finishing a long operation after the connection drops」。
- **沒有 heartbeat。** 網路中斷而兩端都沒有收到通知時，Remote Host 可能在工作完成後才發現，這時結果會保留（AC-23）。加上 heartbeat 會讓短暫的網路問題取消長時間的載入。
- **每台 Remote Host 同時只有一個操作。** 兩個引擎類別和 `prepare` 共用一個 lock，操作也會取得 v0.1.0 使用的 lock。`status`、`verify` 和 `key` 不持有它。`stop` 不等待它：`stop` 為自己的引擎類別留下停止要求，執行中的操作在下載期間和啟動任何服務之前都必須遵守。
- **名稱處理。** 核心不再為現有的 Deployment 填入預設 API 模型名稱，而是使用 Remote Host 已儲存的名稱。只有首次 `deploy` 使用預設值。
- **已儲存的設定。** Basalt 的紀錄新增模型來源、指定的 revision 和 commit。兩個類別的紀錄都新增用來判斷「相同模型」的事實。v0.1.0 的紀錄照原樣接受，由下一個載入模型的操作補齊。
- **已知與 Charter 不同之處。** Charter 只允許每台 Remote Host 有一個 Deployment。對於兩個引擎類別，這個 epic 只防止兩者同時執行；可能仍留有兩份已儲存的設定。見 [OPEN-QUESTIONS.md](../OPEN-QUESTIONS.md) 的「One Deployment across both engine families」。
- **模型儲存。** 從 Hugging Face 下載的 Basalt 模型依 commit 分開存放，和 llama.cpp、vLLM 模型現在的做法相同。RISU 不刪除舊的 revision，所以更換 revision 需要能放下兩份的磁碟空間。
- **載入上限、回覆上限和寬限期**是遠端腳本的輸入，讓測試可以縮短。CLI 不提供這些選項，並有一個測試確認預設值。
- **隨附腳本。** 來自參考網站的部署腳本直接就地修改，這是 [ADR-0007](../../docs/adr/0007-bundled-remote-scripts.md) 預期的做法。該 ADR 也要求每一份遠端腳本都有測試。這個 epic 對 `prepare` 腳本所安裝的內容不照此要求；它們的 lock、中斷和訊息則有測試。見 [OPEN-QUESTIONS.md](../OPEN-QUESTIONS.md) 的「Automated tests for the prepare scripts and the older-glibc path」。
- **架構。** 新程式碼不新增「Remote Host 是 x86_64」的假設。
- **Exit status。** 不新增 exit status。「失敗並已退回」和「失敗而且沒有服務在執行」都是 1，由訊息和 `status` 區分。

## 測試決定

- **好的測試怎麼做。** 對真正的 sshd container 執行安裝好的 `risu` 指令，並判斷 exit status、輸出，以及 container 上可觀察的事實：程序、連接埠、檔案和 Gateway 的回應。它不讀 RISU 的內部函式或檔案格式；升級測試需要當作起點的 v0.1.0 紀錄和程序除外。
- **Seam。** 都是現有的：CLI（主要）、Transport（中斷和失去連線）和遠端腳本（載入上限、CLI 無法產生的狀態）。不新增 seam。
- **替身。** Inference Engine 和 `nvidia-smi` 是替身；sshd、Caddy 和 uv 是真的。llama.cpp、vLLM 和 Basalt 的替身會回報載入了哪個模型，並可設定為載入很慢、啟動時結束、永遠載入不完、停止回應、接受錯誤的 Key，或回覆失敗。替身在 container 啟動時安裝，所以共用的測試 image 不變。會變更 Remote Host 的測試使用自己的 container。只有需要「開放的 Gateway」或「放行其他路徑的 Gateway」的測試（AC-05、AC-19、AC-35、AC-37）會透過遠端腳本 seam 替換 Caddy。
- **短暫存在的程序。** 對 AC-46 和 AC-49，替身會延後回應，測試則在請求或下載進行期間檢查每一個程序。
- **模型 repository。** Hugging Face Hub 也是替身。它在 container 中執行，由 container 內 SSH session 的環境設定指向它，提供一個小模型的兩個 revision，讓 branch 可以移動，下載可以放慢、計數和中斷。
- **Ctrl+C** 會送給在獨立 console 中執行的 `risu` 程序，讓測試在 Windows 上也能運作。
- **測試的用語。** 名稱、註解和 assertion 描述保證的行為。迴歸測試和它的修正放在同一個 pull request。
- **遠端腳本沒有 coverage 數字。** 每張 ticket 的 coverage 報告會列出遠端腳本的哪個測試涵蓋哪一條驗收條件。沒有最低 coverage 百分比。
- **真實主機。** 只有 AC-56 需要。它以唯讀方式載入使用者核准的六個模型。
- **既有範例。** Basalt 的端對端測試、Transport 的斷線測試，以及 container fixture。

## 不在範圍內

- 屬於第二個 epic「主機與下載來源可信」的所有內容。[README](../../README.md) 列出 RISU 沒有檢查的下載。
- ARM64（GB10）和兩台 GB10 連線。分別是第三和第四個 epic。
- 斷線後在 Remote Host 上把操作做完。
- Key 輪替，以及每位 Key Holder 一把 Key。
- `prepare` 對已安裝的 Inference Engine 做了什麼；`prepare` 腳本安裝內容的自動化測試，以及舊版 glibc 路徑的自動化測試。
- 比 `deploy` 寬鬆的 Preflight 條件；「Preflight 不留下檔案」這項測試的缺口；CLI 和核心對 Preflight 通過的兩種定義。
- 兩個引擎類別共用一個 Deployment：在 Basalt 和其他引擎之間更換，仍會換掉 Key，並可能留下兩份已儲存的設定。和 v0.1.0 一樣，這時指令需要 `--engine`。
- 使用其他連接埠或綁定位址的選項；更改 `switch` 的 `--engine` 預設值。
- PyPI、英文和日文訊息、以 macOS 作為 Remote Host。

## 補充說明

**代價。** 使用者已於 2026-12-22 得知這些代價，沒有反對。

- 變更失敗時，服務中斷的時間是失敗的載入加上重新載入先前的模型：以上限計，llama.cpp 和 vLLM 約 30 分鐘，Basalt 約一小時，另外加上檢查時間。
- Basalt 檔案的另一個 revision 需要能放下兩份的磁碟空間，因為舊檔會保留。

**保證的限度。** 檢查只在 RISU 指令執行檢查的當下成立。RISU 除了服務以外不留下任何執行中的程式（[ADR-0006](../../docs/adr/0006-agentless-remote-execution.md)），所以這個 epic 不保證兩次指令之間的情況。這會和 Key 輪替一起考慮。

**重新準備引擎。** 中斷的 `prepare` 可能讓 Inference Engine 的執行檔無法使用。在 `restart` 或 `switch` 之前，請再執行一次 `prepare`。

**撰寫時決定、沒有另外詢問的事項。** 這些由訪談內容推得，但沒有逐項問過使用者。

- 失去連線後，執行中的可能是任一個模型；`status` 會說明是哪一個，以及上一次操作的結果（AC-63）。
- Deployment 不正常時，`status` 仍以 0 結束（AC-34）。不新增 exit status。
- 以完全相同的設定執行 `switch` 不會重新載入模型。branch 移動時，`deploy` 忽略，`switch` 跟隨（AC-03、AC-10）。
- 如果原本只有一個服務在執行，變更失敗時會啟動已儲存的模型一次（AC-16）。
- `restart` 失敗時停止所有服務，不重試；只有回覆檢查失敗時例外（AC-20）。
- `restart` 和 `stop` 在斷線後會繼續（AC-24、AC-60）。
- 未完成的操作由下一個會變更 Deployment 的指令清理（AC-27）。
- 不肯結束的服務會被強制結束（AC-30）。`stop` 會讓 `prepare` 繼續執行（AC-61）。
- 操作期間 `key` 會被拒絕；如果 Remote Host 無法確保同時只有一個操作，指令會拒絕執行（AC-33）。
- 錯誤的 Key 沒有得到 401 就算開放的 Gateway；在變更之前發現時會停止服務（AC-19）。
- 60 秒和 180 秒的上限（AC-22、AC-31）。
- Remote Host 上以路徑指定、之後被就地修改的模型檔，算另一個模型：`deploy` 拒絕它，`switch` 需要先執行 `risu stop`，`restart` 不會載入它（AC-06、AC-11、AC-59）。
- 啟動服務時，回覆檢查在 Gateway 啟動之前進行。執行中的服務忙到無法回應時，會讓它繼續執行（AC-04）。
- 中斷的 `prepare` 會在 60 秒內結束（AC-66）。
- 新安裝的執行檔從下一次以其他設定執行 `switch` 起使用（AC-07）。
- v0.1.0 啟動的操作仍在執行時，`stop` 會被拒絕（AC-33）。

**審查檔案。** 審查檔案描述的所有事項都在 `origin/main` 上解決之後，才會 commit。在那之前，commit 的文件只描述保證的行為。這是「審查檔案寫好就 commit」這條流程規則的例外。
