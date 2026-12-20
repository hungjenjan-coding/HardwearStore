# 專案索引（AI 先讀這份）

> 最後核對：commit `42e9af0`（2026-12-20）。程式碼和這裡不一致時，以程式碼為準，並順手修正這裡。

## 這是什麼

五金行（舅舅的店）的**銷貨記錄桌面程式**：新增銷貨單、查詢/修改/刪除、公司資料、列印請款單（Word）與地址標籤（Word）。
單機使用，資料存在本機 SQLite（`shop.db`）。UI 與註解以繁體中文為主。

- 語言/套件：Python 3、PyQt6（畫面）、sqlite3（內建）、docxtpl + python-docx（Word 輸出）
- 平台：主要 Windows（`.bat`），另有 macOS 的 `.command`
- 進入點：`src/main.py`

**路徑慣例：** 這份文件裡所有路徑都相對於 `src/`。`src/` 就是專案根目錄（`app/paths.py` 的 `BASE_DIR` 指向它）。

## 資料夾地圖

| 路徑 | 做什麼 | 細節 |
|---|---|---|
| `main.py` | 啟動：備份 DB → `init_db()` → 建 Qt 視窗 | 本頁「啟動流程」 |
| `app/` | 核心邏輯：路徑、資料模型、資料庫、列印、備份 | [app.md](app.md)、[app-database.md](app-database.md) |
| `app/ui/` | 三個分頁的畫面邏輯 + 主視窗 + 縮放 | [app-ui.md](app-ui.md) |
| `app/assets/` | icon、按鈕圖、兩個 Word 模板（請款單、標籤） | [app.md](app.md) |
| `merge/` | 把兩台電腦的 `shop.db` 合併成一個（網頁一題一題選） | [merge.md](merge.md) |
| `scripts/` + 根目錄 `*.bat` | 安裝 / 啟動 / 更新腳本、列公司的小工具 | [scripts.md](scripts.md)（部分過時） |
| `local/` | 這台電腦自己的資料：DB、備份、本機設定 | [local.md](local.md) |
| `notes/` | **給人學語法的小抄，AI 不用讀**（除了 `note_call_chains.md`，已搬到 [flows.md](flows.md)） | — |

## 依賴方向（不能反向、不能繞圈）

```
main.py → app/ui/mainwindow.py → app/ui/{add,search,company}_page.py → app/database.py → app/models.py
                                          └→ app/print.py ──────────────┘          app/paths.py（最底層，誰都能 import，它不 import 專案內任何東西）
```

- `ui` 只呼叫 `database` 函式，**SQL 只能出現在 `database.py`**。
- `database.py` 不可 import 任何 `app.ui`。
- `models.py`、`paths.py` 不 import 專案內其他模組。
- `merge/` 與 `scripts/*.py` 是獨立工具，**只用標準函式庫**，不 import `app/`（所以表欄位在 `merge.py` 裡有一份重複，見下方「同一規則散在多處」）。

## 啟動流程（`main.py`）

1. `backup_database()`：把 `local/shop.db` 備份到 `local/backup/`（必須在 `init_db` 之前）
2. `init_db()`：`CREATE TABLE IF NOT EXISTS` 七張表，品名清單是空的才塞預設品名
3. 強制亮色主題，建 `QApplication`，設 icon
4. `MyApp()`（`app/ui/mainwindow.py`）載入 `userinterface.ui`，建三個分頁物件，接跨頁通知，套用等比例縮放

## 想改 X → 看哪裡

| 想做的事 | 先看 |
|---|---|
| 改畫面版面、元件位置 | `app/ui/userinterface.ui`（Qt Designer）；元件名稱對應見 [app-ui.md](app-ui.md) |
| 改某按鈕按下去的行為 | [flows.md](flows.md) 找該動作的呼叫鏈 |
| 加/改資料表欄位 | [app-database.md](app-database.md)「改表結構要動哪些地方」 |
| 改稅率 | 在 `local/local_config.json` 加 `"tax_rate": 0.08`（只影響這台電腦）；預設與讀取在 `app/paths.py` 的 `TAX_RATE` |
| 改稅金計算方式 | 見下方「同一規則散在多處」 |
| 改請款單/標籤的版面 | Word 模板 `app/assets/*.docx`；排版（A4 拼 A6、twip 尺寸）在 `app/print.py` |
| 改會計週期/結算日邏輯 | `app/print.py` 的 `period_of`、`split_by_settle_day`；公司結算日存法見 [app-database.md](app-database.md) |
| 改輸出資料夾 | `local/local_config.json` 的 `export_dir`，程式在 `app/paths.py` |
| 合併兩台電腦資料 | [merge.md](merge.md) |

## 同一規則散在多處（改一個要全部檢查）

| 規則 | 出現位置 |
|---|---|
| 稅金 = 其他品項加總 × 稅率，無條件進位（稅率只定義在 `paths.TAX_RATE`，已集中） | 算法 `calc_tax` 仍各有一份：`ui/add_page.py`、`ui/search_page.py` |
| 「品名含『稅』= 稅額那一列」 | `ui/add_page.py:is_tax`、`ui/search_page.py:is_tax`、`models.py:AllQuotesCurrentPeriod`（`'稅' not in item_name`） |
| 「稅金、運費不問加工/庫存，存 NULL」 | `ui/source_dialog.py:SKIP_WORDS`（含「稅」「運費」） |
| 七張表的欄位 | `database.py:_create_tables`、`merge/merge.py:EXPECTED_COLUMNS`（不一致時合併會直接停下） |
| 結算日 0 = 月底 | `database.py:MONTH_END`、`print.py`、`ui/company_page.py` 的 `read_settle_day`/`show_settle_day`、`merge.py:settle_text` |
| 品項表欄位（新增頁 10 欄；查詢頁 10 欄 + 最後一欄「分類」） | `ui/add_page.py:ITEM_COLUMNS`、`ui/search_page.py:ITEM_COLUMNS`；欄位的屬性名稱必須和 `models.Item` 的屬性同名（用 `Item(**values)` 建立，不靠順序） |

## 專案慣例

- 資料庫寫入函式回傳**狀態字串**（`"Success"` / `"IntegrityError"` / `"NotFound"` / `"AlreadyQueued"`），不丟例外；查詢單筆回 `None`、多筆回 `[]`。
- 金額、數量都是**整數**（台幣沒有小數）；日期一律 `'YYYY-MM-DD'` 字串（字串比大小 = 日期先後）。
- 每個函式開頭有 `print('檔名 函式名()')` 的追蹤輸出（除錯用，不是 logging）。
- 頁面物件（`AddPage` 等）在主視窗必須存成 `self.xxx`，否則被 GC，按鈕失效。
- `.bat` 內容必須純 ASCII（中文版 Windows 以 Big5 讀 `.bat`，UTF-8 中文會被當成指令）。
- 使用者是不懂技術的長輩：錯誤訊息要能直接顯示給使用者看（中文白話）。

## 文件維護

改了資料夾職責、依賴方向、資料表、跨檔流程時，更新對應的 `.md` 與上方「最後核對」commit。
只寫程式碼讀不出來的東西（職責、依賴、不變條件、坑），不要抄函式簽名。
