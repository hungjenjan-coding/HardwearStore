# `merge/`：合併兩台電腦的 `shop.db`

對應 `src/merge/`。回到 [INDEX.md](INDEX.md)。最後核對：commit `42e9af0`。

## 用途

舅舅和阿嬤各用各的電腦輸入資料，偶爾要把兩份 `shop.db` 合成一份。平常不用。
給使用者的操作步驟在 `merge/合併說明.txt`（白話中文，AI 不必重述）。

## 檔案

| 檔案 | 說明 |
|---|---|
| `merge.py` | 全部邏輯（約 800 行）。只用標準函式庫，**不 import `app/`**，不需先 `setup.bat` |
| `合併.bat` | 雙擊入口：找 Python → `python merge.py` |
| `合併說明.txt` | 給使用者看的步驟與「網頁上每種題目怎麼選」 |
| `__pycache__/` | 忽略 |

## 流程（`run(folder)`）

1. `find_inputs`：資料夾第一層**剛好 2 個 `.db`**才執行，且任何一個不能叫 `shop.db`（會撞輸出檔名）；否則 `MergeError`（訊息直接給使用者看）。
2. `Side(idx, path)`：以**唯讀**（`mode=ro` URI）開檔、`check_database` 驗證 → 讀進記憶體。驗證包含：七張表的欄位集合與 `EXPECTED_COLUMNS` 完全一致、舊的 `payments` 表若有資料就拒絕、`PRAGMA foreign_key_check`。
3. `scan(sides)`：比對，產出「疑點清單」和「自動處理說明」。疑點類型：公司編號相同但內容不同；編號不同但名稱相似（`names_similar`，相似度門檻 `SIMILAR_RATIO = 0.8`，會先把臺/台等異體字正規化）；同公司同日有完全相同或不同的單；數量×單價≠金額；常用品名清單不同；待印佇列會被清空的提醒。
4. `ask_in_browser`：起一個本機 HTTP server（`ThreadingHTTPServer`）開網頁，一題一題選；全部選完才能按「確認並開始合併」。沒有疑點時改用終端機 `input()` 確認。取消 → 不產生任何檔案。
5. `build_plan` → `write_database`：寫出新的 `shop.db`（放在 merge 資料夾）→ `write_report`：產出 `合併報告_….txt`。

## 規則與不變條件

- 兩個來源檔**只讀不改**；中途出錯/取消不會留下半成品。
- **任何疑點都不自動處理**，一定要使用者選。
- 單號 `order_id`、品項號 `item_id` **全部重新編號**（依訂單日期排序）。
- 待印標籤、待印請款單**清空**，`next_label_cell` 歸零。
- 公司編號是唯一身分：編號相同 = 同一家。
- 合併完成後資料夾裡會有 3 個 `.db`，再次執行會被擋下（故意的）。
- 測試：`python merge.py <資料夾>` 掃描指定資料夾。

## 與主程式的耦合點（改主程式時要同步）

- `EXPECTED_COLUMNS` 是 `app/database.py:_create_tables` 的**手動複製**：主程式加/改欄位或表，這裡要同步改，否則合併一律失敗（「資料表結構跟目前的程式不一致」）。
- 寫出的新資料庫必須符合主程式的 CHECK/外鍵（如 `settle_day` 0..31、`source IN ('加工','新品')`）。
- 更新器（`update.ps1`）更新時 `merge/` 資料夾裡的檔案會被收走；使用說明要求先把新 `shop.db` 放進 `local/` 再更新。
