# `app/`：核心邏輯層

對應 `src/app/`（不含 `ui/`，見 [app-ui.md](app-ui.md)；資料庫細節見 [app-database.md](app-database.md)）。
回到 [INDEX.md](INDEX.md)。最後核對：commit `42e9af0`。

## 檔案

| 檔案 | 職責 | import（專案內） |
|---|---|---|
| `paths.py` | 所有路徑的唯一來源：`DB_PATH`、`BACKUP_DIR`、`EXPORT_DIR`、模板路徑、`asset_path()`、`ui_path()`；讀 `local/local_config.json` | 無 |
| `models.py` | 資料類別：`Company`、`Item`、`Quote`、`AllQuotesCurrentPeriod` | 無 |
| `database.py` | 全部 SQL。CRUD + 兩個列印佇列 | `models`、`paths` |
| `print.py` | 請款單（算會計週期、填 Word 模板、A6 拼 A4）與地址標籤（22 格） | `database`、`models`、`paths` |
| `backup.py` | 開程式時備份 `shop.db`，保留 7 天 | `paths` |
| `assets/` | `icon.ico`、`trash.png`、`nobgpencil.png`、`請款單模板.docx`、`標籤模板.docx` | — |

`__init__.py` 是空的。

## 依賴與被依賴

- 被 `main.py`（`backup_database`、`init_db`、`asset_path`）和 `app/ui/*` 使用。
- `print.py` **不經過 UI**：UI 呼叫它，它呼叫 `database`。UI 以 `from app import print as invoice_printer` 引入（避開內建 `print`）。

## 各檔重點與坑

### paths.py
- `BASE_DIR` = `app/` 的上一層 = `src/`。**搬動 `paths.py` 的層級就要改這行。**
- 匯入時就會 `os.makedirs(local/)`、建立 `EXPORT_DIR`（副作用在 import 當下發生）。
- `TAX_RATE`：營業稅率，預設 `0.05`；`local_config.json` 的 `tax_rate`（0 以上、小於 1 的數字）可覆寫，寫錯退回預設並印訊息。`add_page.py`、`search_page.py` 都從這裡 import，不再各自定義。只影響之後算出的稅金，已存單據的稅金列是固定金額。
- `EXPORT_DIR`：預設 `~/Documents/HardwareStore匯出`；`local_config.json` 的 `export_dir` 可覆寫（支援 `~` 與環境變數）；設定的路徑建不起來就退回預設。
- 讀設定檔用 `utf-8-sig`（容許記事本的 BOM）；壞檔/不存在 → 全用預設，不報錯。

### models.py
- `Item.source`：`"加工"` / `"新品"` / `None`（稅金、運費為 `None`）。
- `NOTE_OPTIONS = ["友川", "磨利"]`：備註下拉選單的常用選項（新增頁、查詢頁修改狀態共用；備註仍可自由打字）。
- `Item.item_id`、`Quote.order_id` 存進 DB 前是 `None`，存成功後由 `database` 回填。
- `Quote.items` 預設 `None` → 建構時換成新 list（避免可變預設值共用）。
- `AllQuotesCurrentPeriod`：一個會計週期的彙總。`month_amount`（非稅品項加總）、`month_tax`（品名含「稅」者加總）、`month_total`。
  `month_name` 規則：週期**開始日**在 15 號（含）以前算當月，之後算下個月（12 月之後接 1 月）。
  該判斷是靠 `'稅' in item_name`，與 UI 的 `is_tax` 同一規則（見 INDEX「同一規則散在多處」）。

### print.py
- 流程（UI 在「匯出請款單」）：`invoice_data()` 驗證/計算 → `database.enqueue_invoice()` 入佇列 → 使用者選「全部列印」→ `print_pending_invoices()`。
- `print_pending_invoices()` 回傳 `(請款單路徑, 標籤路徑, 失敗清單)`：
  - 佇列空 → `(None, None, [])`
  - 失敗（例如那段日期的單後來被刪光）的項目**不標記已印**、不印標籤，留在佇列
  - 成功的公司會 `enqueue_label` 後立刻 `print_pending_labels()`（同一家公司只會有一張標籤）
- `invoice_data` 的錯誤用 `ValueError`，**訊息直接顯示給使用者**。
- 會計週期：`period_of(d, settle_day)` 回傳 `(開始, 結束)`；`settle_day == MONTH_END(0)` 或超過當月天數 → 月底結算。`split_by_settle_day` 把範圍內的單分週期；**最後一個週期 = 結束日所在的「本期」**，前期若沒有單則不印。
- 總欠額 = 前期各期（金額+稅）加總 + 本期（金額+稅）。
- 排版：模板是 A6，`merge_invoices_to_a4` 以 twip 為單位手動拼成 A4（2 欄 × 3 列、`INVOICES_PER_SHEET = 6`），印完沿線裁開。標籤一頁 22 格（2 欄 × 11 列）（`LABELS_PER_SHEET`，一列兩格）。
- 渲染用 `autoescape=True`：公司名/地址含 `& < >` 時不跳脫整格文字會消失。
- 檔名用公司編號不用名稱（名稱可能含不合法檔名字元）。
- `print_pending_labels()` **每次都從貼紙左上角第一格開始**，印完 `next_label_cell` 重設為 0。`print_labels` 的 `skip` 參數與 `database.get_next_label_cell/set_next_label_cell` 目前沒有任何呼叫者（保留給「貼紙用過一部分」的功能）。
- `approve_invoice(company_id)` 只是 `enqueue_label` 的別名，專案內沒有呼叫者。
- 檔尾 `if __name__ == '__main__'` 是手動測試（寫死公司 `"2-3"`），不是正式入口。

### backup.py
- `backup_database()`：用 `sqlite3` 的 `backup()` 複製（資料庫寫到一半也能備份成完整檔）；失敗只印訊息，不阻止程式開啟。檔名 `shop_YYYYMMDD_HHMMSS.db`。
- `remove_old_backups()` 看檔名時間而非檔案修改時間；不符合命名格式的檔案不動。
- 還原：關程式，把備份複製到 `local/` 改名 `shop.db`。

## 改這裡之前要知道

- 加新路徑/新資料檔：放進 `local/` 並在 `paths.py` 加常數（更新器會保留整個 `local/`）。
- 動 `database.py` 的表結構：見 [app-database.md](app-database.md)「改表結構要動哪些地方」。
