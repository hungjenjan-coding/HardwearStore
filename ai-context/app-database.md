# `app/database.py`：資料庫層

單一檔案（約 850 行），所有 SQL 都在這。回到 [INDEX.md](INDEX.md)、[app.md](app.md)。最後核對：commit `42e9af0`。

## 規則

- 外面只呼叫函式，不寫 SQL；`database.py` 不 import `app.ui`。
- 每個函式自己 `get_connection()`（開了 `PRAGMA foreign_keys = ON`）、`try/finally close()`。
- **寫入類回傳狀態字串**，不丟例外：`"Success"`、`"IntegrityError"`（編號重複 / 必填是 None / 外鍵擋住 / CHECK 不符 / 整數溢位）、`"NotFound"`（要改/刪的不存在）、`"AlreadyQueued"`（只有 `enqueue_*`）。
- 查詢：單筆查不到 `None`；多筆查不到 `[]`。
- 日期是 `'YYYY-MM-DD'` 字串，區間查詢含頭尾。
- 動 `shop.db` 的檔案位置只透過 `paths.DB_PATH`。

## 資料表（`init_db()` 建立，`CREATE TABLE IF NOT EXISTS`）

```
companies      company_id TEXT PK（自訂編號如 "2-3"，NOT NULL）, name NOT NULL, address, zip_code,
               settle_day INTEGER NOT NULL DEFAULT 0 CHECK 0..31     -- 0 = 月底
sales_orders   order_id INTEGER PK AUTOINCREMENT, company_id FK→companies, order_date TEXT NOT NULL
order_items    item_id PK AUTOINCREMENT, order_id FK→sales_orders, item_name NOT NULL,
               outer_diameter REAL, thickness REAL, angle REAL, inner_diameter REAL, teeth INTEGER,
               quantity INTEGER NOT NULL DEFAULT 1, unit_price INTEGER NOT NULL, amount INTEGER NOT NULL,
               note TEXT, source TEXT CHECK IN ('加工','庫存')          -- NULL = 不算（稅金、運費）
item_catalog   item_name TEXT PK                                          -- 品名下拉選單
label_queue    queue_id PK, company_id FK, created_at, printed_at        -- printed_at NULL = 待印
invoice_queue  queue_id PK, company_id FK, start_date, end_date, created_at, printed_at
settings       key TEXT PK, value TEXT                                    -- 目前只有 'next_label_cell'
```

關係：`companies 1—N sales_orders 1—N order_items`；兩個佇列各 N—1 `companies`。
「品名含『稅』的那個品項」代表該單稅額，沒有獨立欄位。
`item_catalog` 第一次建表（空表）時塞入 `DEFAULT_CATALOG_ITEMS`（高速鋼鋸片、鎢鋼鋸片、鋼丸鋸、立銑刀、丸刀、焊刃側銑刀、磨利、運費、稅金）；之後使用者拿掉的不會復活。

## 函式一覽（簽名看程式；這裡只記行為與坑）

| 區塊 | 函式 | 備註 |
|---|---|---|
| 連線 | `get_connection`、`init_db` | `init_db` 每次開程式都跑，要保持冪等 |
| 公司 | `add_company`、`get_company`、`update_company`、`delete_company` | 回傳 `Company`；`company_id` 不可改 |
| | `delete_company` | 同一交易先刪 `invoice_queue`、`label_queue` 再刪公司；**有銷貨單 → `IntegrityError` 且佇列刪除一併 rollback** |
| 公司（未被呼叫） | `get_all_companies`、`get_companies_with_quotes`、`get_settle_day`、`set_settle_day` | 專案內目前沒有呼叫者 |
| 銷貨單 | `add_quote`、`update_quote`、`delete_quote` | 一張單 = 單頭 + 多品項，**同一交易**；成功後才回填 `order_id` / `item_id` |
| | `update_quote` | 做法：更新單頭 → **刪光舊品項 → 重新插入**，所以舊 `item_id` 作廢 |
| | `delete_quote` | 先刪 `order_items` 再刪 `sales_orders`（外鍵順序） |
| 銷貨單查詢 | `get_quote`、`get_quotes_by_company/date/item` | 都經 `_fetch_quotes`；結果依 `order_date, order_id` 由舊到新；公司名稱用子查詢帶出 |
| | `get_quotes_by_item` | `LIKE '%品名%'`，已跳脫 `% _ \`；**回傳整張單的全部品項**，不只符合的那項 |
| 加工/庫存 | `get_last_source` | 該品名最近一次非 NULL 的 `source`，給對話框預設值 |
| 品名清單 | `get_catalog_items`（有用）、`add_catalog_item`、`delete_catalog_item`（未被呼叫） | 目前 UI **沒有**編輯品名清單的功能 |
| 標籤佇列 | `enqueue_label`、`get_pending_labels`、`mark_labels_printed` | 未印的同公司不重複入列；`mark_labels_printed` 同時寫 `next_label_cell` |
| | `get_next_label_cell`、`set_next_label_cell` | 未被呼叫 |
| 請款單佇列 | `enqueue_invoice`、`get_pending_invoices`、`mark_invoices_printed` | 只存「公司 + 日期範圍」，**印的時候才算金額**，所以印出的永遠是最新資料 |

內部函式：`_create_tables`、`_fill_default_catalog`、`_insert_items`、`_get_items`、`_build_quote`、`_fetch_quotes`。

## 改表結構要動哪些地方

`CREATE TABLE IF NOT EXISTS` **不會**改已存在的表：
- 測試用的 `shop.db` 可刪掉讓它重建；**使用者電腦上的不能刪**，要另外寫 migration（目前專案裡沒有 migration 機制）。`update.bat` 只換程式碼、不動 `local/shop.db`，所以改了表卻沒 migration，舊資料庫就會對不上。
- 加欄位時要一起改：
  1. `database._create_tables` 與相關 INSERT/SELECT（`_insert_items`、`_get_items`、`_COMPANY_COLUMNS`、`_QUOTE_COLUMNS`）
  2. `models.py` 對應屬性（`Company(*row)`、`Item(*row)` 依**欄位順序**位置展開，順序要對）
  3. `merge/merge.py` 的 `EXPECTED_COLUMNS` 與寫入邏輯（不一致時合併會直接停下）
  4. 相關 UI（`ITEM_COLUMNS` 等，見 [app-ui.md](app-ui.md)）
  5. `scripts/list_companies.py`（若動到 `companies`）

## 單獨執行

`python -m app.database`（在 `src/` 底下）→ 只建表。
