# 動作 → 呼叫鏈 → 終點

回到 [INDEX.md](INDEX.md)。路徑相對於 `src/`。原檔是 `notes/note_call_chains.md`（已搬到這裡）；最後核對：commit `42e9af0`。

「終點」= 呼叫鏈最後做事的地方（資料庫函式、跳出的訊息框、或改了畫面上的某個元件）。
資料庫函式內部的小函式（`get_connection`、`_fetch_quotes` 等）沒有往下展開，資料庫函式就算終點。
`db.xxx` = `app/database.py`；`invoice_printer.xxx` = `app/print.py`。

## 查詢頁 `app/ui/search_page.py`

| 動作 | 呼叫鏈 | 終點 |
|---|---|---|
| 按「查詢」、改開始或結束日期、改品名 | `refresh_query_table` → `_collect_filtered_quotes` → `db.get_quotes_by_company`、`get_quotes_by_item` 或 `get_quotes_by_date`；再回到 `refresh_query_table` → `_append_header_row`、`_append_item_row`、`_clear_totals` | 表格重畫完、下方三個金額清空 |
| 打公司編號 | `on_company_id_changed` → `db.get_company`；有查到公司再接 `refresh_query_table`（鏈同上） | 公司名稱標籤更新，加上表格重畫 |
| 點表格某一列 | `_on_selection_changed` → `_selected_order_id`、`db.get_quote` → `split_tax` → `_show_totals` | 下方金額、稅、總計更新 |
| 按 🗑️ | `delete_order` → `_selected_order_id`、`db.get_quote` → 確認框 → `db.delete_quote` → `_end_edit` → `refresh_query_table` | 單被刪掉、表格重畫 |
| 按 ✏️ | `toggle_edit` → `start_edit` → `db.get_quote` → `_append_header_row`、`_append_item_row` → `_update_edit_totals` → `_show_totals` | 表格進入修改狀態、金額顯示 |
| 修改狀態下改格子 | `_on_item_changed` → `_update_edit_totals` → `_show_totals` | 該列總額、稅、總計重算 |
| 按「更新交易紀錄」 | `save_edit` → `collect_items` → `db.update_quote` → `_end_edit` → `refresh_query_table` | 資料庫更新、回到查詢狀態 |
| 按「匯出請款單」 | `print_invoice` → `invoice_printer.invoice_data` → `db.enqueue_invoice` → 選「全部列印」才接 `_print_pending_invoices` → `invoice_printer.print_pending_invoices` → `os.startfile` | 開啟 Word 檔 |

## 新增頁 `app/ui/add_page.py`

| 動作 | 呼叫鏈 | 終點 |
|---|---|---|
| 打公司編號 | `on_company_id_changed` → `db.get_company` | 公司名稱標籤更新 |
| 輸入列打數量或單價 | `recalculate_input_amount` → `_input_text`、`parse_number` | 金額格更新 |
| 輸入列選品名 | `on_item_name_changed` → 稅金時接 `_fill_input_tax` → `_calc_tax`；一般品項則接 `recalculate_input_amount` | 輸入格鎖住或解鎖、金額更新 |
| 輸入列按 Enter | `on_input_enter` → 跳到下一格；沒有下一格就接 `add_item_row` | 游標移動，或進入新增 |
| 按「新增」 | `add_item_row` → `_append_show_row`、`clear_input_row`、`update_tax_row`、`update_total`、`_focus_first_input` | 顯示表多一列、總金額更新 |
| 按 🗑️ | `remove_item_row` → `update_tax_row` → `update_total` | 該列刪掉、總金額更新 |
| 按「儲存」 | `save_entry` → `db.get_company` → `ask_sources`（按取消就中止）→ `db.add_quote` → `on_quote_saved`（= `searchpage.refresh_query_table`，在 `mainwindow.py` 接線）→ `clear_entry_form` | 資料庫新增、查詢頁刷新、表單清空 |

## 公司頁 `app/ui/company_page.py`

| 動作 | 呼叫鏈 | 終點 |
|---|---|---|
| 新增區按 Enter | `_on_add_enter` → 跳下一格；沒有下一格就接 `add_company` | 游標移動，或進入新增 |
| 按「新增公司」 | `add_company` → `read_settle_day` → `db.add_company` | 資料庫新增、輸入框清空 |
| 打查詢編號 | `search_company` → `db.get_company` → `show_settle_day` | 右邊四格填入公司資料 |
| 按「修改客戶資料」 | `edit_company` → `db.update_company` | 資料庫更新 |
| 按「清除客戶資料」 | `delete_company` → 確認框 → `db.delete_company` → `_clear_edit_fields` | 公司刪掉、右邊清空 |

## 備註

- `refresh_query_table` 是查詢頁最大的匯集點：查詢鍵、兩個日期、品名、公司、刪除、修改完成都會走到它，新增頁存檔後也會通知它。
- 公司頁右邊沒有「查詢」按鈕：`search_company` 直接接編號框的 `textChanged`（舊註解提到的 `_on_search_id_changed` 已不存在，註解已更正）。
- `delete_company` 清空編號框會再觸發一次 `search_company`（`textChanged` 的副作用），結果無害。
- 「存檔後通知查詢頁」的接線已核對：`mainwindow.py` 的 `AddPage(self, on_quote_saved=self.searchpage.refresh_query_table)`。

## 跨檔流程

### 啟動
`main.main` → `backup.backup_database` → `database.init_db`（`_create_tables`、`_fill_default_catalog`）→ `QApplication` → `MyApp()`（`SearchPage` → `AddPage` → `CompanyPage` → `_fit_to_screen`）→ `qt_app.exec()`。

### 請款單 + 地址標籤（跨 UI / print / database）
1. 查詢頁按「匯出請款單」→ `SearchPage.print_invoice`：`invoice_printer.invoice_data`（驗證；失敗是 `ValueError` 直接顯示）→ `db.enqueue_invoice`（已在佇列回 `AlreadyQueued`）。
2. 跳出「全部列印 / 繼續累積」。累積時只是佇列變長，一次只能一家公司，要多家就換公司再按。
3. 「全部列印」→ `_print_pending_invoices` → `print.print_pending_invoices`：逐筆 `invoice_data` → `merge_invoices_to_a4`（A4 拼 4 張）→ `db.mark_invoices_printed`（失敗的留在佇列）→ 對成功的公司 `db.enqueue_label` → `print.print_pending_labels` → `print_labels` → `db.mark_labels_printed`。
4. 回到 UI：用 `open_path` 以預設程式開啟 `.docx`；沒有 Word 就開資料夾並顯示路徑。
輸出位置：`paths.EXPORT_DIR`（預設 `~/Documents/HardwareStore匯出`，可被 `local/local_config.json` 覆寫）。

### 修改一張單（查詢頁修改狀態）
`toggle_edit` → `start_edit`（`editing_quote` 設為該 `Quote`、表格換成只剩這張）→ 改格子時 `_on_item_changed` 重算（受 `_updating` 旗子保護）→ `save_edit` → `collect_items` → `db.update_quote`（刪光舊品項重寫）→ `_end_edit` → `refresh_query_table`。再按一次 ✏️ = 放棄。
