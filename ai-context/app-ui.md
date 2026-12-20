# `app/ui/`：畫面層

對應 `src/app/ui/`。回到 [INDEX.md](INDEX.md)。各動作的呼叫鏈見 [flows.md](flows.md)。最後核對：commit `42e9af0`。

## 結構

畫面不是用程式碼畫的：**三個分頁共用同一個 `userinterface.ui`**（Qt Designer 檔），每頁一個 `.py` 負責「按了會做什麼」。
`.py` 用 `findChild(元件類別, "objectName")` 找元件，再 `signal.connect(函式)`。

| 檔案 | 職責 |
|---|---|
| `userinterface.ui` | 三個分頁的版面（XML，約 1500 行）。元件座標是**固定座標**，不是 layout |
| `mainwindow.py` | `MyApp(QMainWindow)`：載入 `.ui`、建三頁、接跨頁通知、套縮放 |
| `add_page.py` | 第 1 頁 `AddPage`：新增銷貨單 |
| `search_page.py` | 第 2 頁 `SearchPage`：查詢 / 修改 / 刪除、匯出請款單（最大的檔，約 870 行） |
| `company_page.py` | 第 3 頁 `CompanyPage`：公司資料 CRUD |
| `source_dialog.py` | 儲存時跳出的「加工 / 新品」視窗，和 DB 值 ↔ 畫面文字的轉換（只有 None ↔「不算」） |
| `scaling.py` | `ProportionalScaler`：視窗大小變了就等比例縮放所有元件 |

## 依賴

- `mainwindow` → 三個 page、`scaling`、`paths.ui_path`
- `add_page` → `database`、`models`、`paths.asset_path`、`source_dialog.ask_sources`
- `search_page` → `database`、`models`、`print`（別名 `invoice_printer`）、`paths`、`source_dialog`
- `company_page` → `database`、`models`
- `source_dialog` → `database`
- **三個 page 彼此不 import**，要通知別頁一律由 `mainwindow` 用回呼接線。

## 跨頁接線（只有一條）

`mainwindow.py` 先建 `SearchPage`，再建 `AddPage(self, on_quote_saved=self.searchpage.refresh_query_table)`。
新增頁存檔成功後呼叫 `on_quote_saved()` → 查詢頁重新查詢。`CompanyPage` 不通知任何人。
（所以建構順序有意義：查詢頁必須先建。）

## 通用機制與坑

- **頁面物件必須存成 `self.xxx`**（`self.searchpage` 等），否則被回收、按鈕失效。`self.scaler` 同理。
- `.ui` 的日期預設都是 2000/1/1：每頁在 `__init__`/`_setup_widgets` 裡 `setDate(今天)`，否則查詢只會查到那天。
- 按鈕圖示用 `asset_path("xxx.png")`，`.ui` 裡只寫檔名是找不到的。
- 元件名稱（`objectName`）改了要同步改各頁的 `_find_widgets`/`_bind_widgets`，打錯會拿到 `None`。
  各頁用到的名稱列在各檔開頭的 docstring，實際以 `_find_widgets()` / `_bind_widgets()` 為準。注意：查詢頁沒有公司下拉選單（只有編號框 + `company_label_2`），品名是 `itemname_comboBox`；公司頁右邊沒有「查詢」按鈕，編號框 `textChanged` 直接觸發 `search_company`。
- 重複定義：`show_cursor_tip`（滑鼠旁小提示）在 `add_page.py`、`search_page.py`、`company_page.py` 各一份；`note_tip` 在 `add_page.py`、`search_page.py` 各一份。
- 數字輸入：使用者輸入最多 9 位數（`MAX_NUMBER`），算出來的金額上限 `MAX_AMOUNT`（約 10^18，避免超過 SQLite 整數上限）。`add_page.parse_number`、`search_page.to_number` 是兩份各自的實作。

## 各頁重點

### AddPage（第 1 頁）
- 上方「輸入表」固定 1 列，下方「顯示表」是已加入的品項。按「新增」把輸入列搬到顯示表；按「儲存」才寫 DB。
- Enter 跳格順序 `INPUT_ORDER`（金額跳過）；備註格按 Enter = 按「新增」。
- 備註是可打字的下拉選單（空白 / 友川 / 磨利，選項在 `models.NOTE_OPTIONS`，兩頁共用）；稅金模式下和其他輸入格一樣鎖住並清空。
- 稅金：品名含「稅」→ 其他格鎖住，金額 = 顯示表其他品項加總 × 5%（`Decimal` 無條件進位）；稅金列固定放最下面，品項增刪時自動重算。
- 儲存流程：驗證公司（編號要含 `-`、公司存在、至少一項）→ 組 `Item` → `ask_sources`（取消就不存）→ `db.add_quote` → 成功才呼叫 `on_quote_saved`、清空表單。
- `add_page.py` 同時放 `calc_tax`、`is_tax`、`parse_number` 等工具函式（`search_page.py` 另有一份）。

### SearchPage（第 2 頁）
- **兩種狀態**：`self.editing_quote is None` = 查詢狀態（表格唯讀）；是 `Quote` = 修改狀態（表格只剩該單、格子可改）。
- `self._updating`：程式自己改格子時設 `True`，擋掉 `itemChanged` 的遞迴重算。**改表格內容的程式碼要遵守這個旗子。**
- 表格結構：每張單先一條「分隔列」（單號/日期/公司），下面接該單的品項列（11 欄，最後一欄「分類」）；每格用 `ORDER_ID_ROLE` 藏單號，點哪一列都知道是哪張單。
- 查詢條件（`_collect_filtered_quotes`）：填了公司 → `get_quotes_by_company`；填了品名 → `get_quotes_by_item`；兩個都填取**單號交集**；都沒填 → `get_quotes_by_date`。開始日 > 結束日時當作不限日期。
- 日期、品名一改就自動重新查詢；`refresh_query_table` 是匯集點（修改狀態下一開頭就 return）。
- **修改狀態借用搜尋列**：公司編號框 = 這張單的公司（可改）、右邊日期框（`enddate_dateedit`）= 這張單的日期（可改）、左邊日期框唯讀；
  進入前的值存在 `_saved_filters`，離開時 `_restore_filters` 還原（所以改完那張單可能因不符合原篩選而不在表格裡）。
  `_update_edit_header` 讓分隔列、標題跟著改；`save_edit` 以這兩個框為準，公司查不到就擋下留在修改狀態。
- 修改狀態下「備註」格是下拉選單（`NOTE_OPTIONS`，可打字）；`_text(row, col)` 遇到放元件的格子會讀元件的 `currentText()`。
- 所有輸入框 / 下拉選單的字型都是 22px（跟表格一樣）：**表格格子裡的元件不會自動繼承表格的 `font-size`**（第 1 頁輸入列在視窗顯示前就建好，會停在預設 9pt、也不會跟著縮放）；所以 `.ui` 兩個表格（`iteminformationinput_table`、`iteminformation_table_2`）的樣式表多了 `QTableWidget QLineEdit, QTableWidget QComboBox, QTableWidget QComboBox QAbstractItemView` 規則，`scaling.py` 縮放樣式表時會一起算。`itemname_comboBox` 在 `.ui` 裡自己設了樣式。新增表格內元件時不用再設字體。
- 匯出請款單：先用 `invoice_printer.invoice_data` 驗證 → `db.enqueue_invoice` → 問「全部列印 / 繼續累積」→ 全部列印才合併輸出並用預設程式開 `.docx`（沒有 Word 就開資料夾並提示路徑）。一次只能一家公司。

### CompanyPage（第 3 頁）
- 左：新增；右：用編號查詢、修改、刪除（刪除要確認；有銷貨單的公司會被外鍵擋下）。
- 結算日：數字框填 1~31，或勾「月底」（存 0，數字框變灰）；數字框空白且沒勾 = 月底。
- 刪除後清空編號框會再觸發一次 `search_company`（`textChanged` 的副作用，無害）。

### source_dialog
- `needs_source(item_name)`：品名含「稅」或「運費」不問，存 `None`。
- 預設值 `default_source`：該品名上次標記的來源，沒有就「新品」。
- 搜尋頁修改狀態的「分類」欄用同一組 `SOURCE_TEXTS`（加工 / 新品 / 不算）。

### scaling
- `.ui` 是固定座標，Windows 顯示比例 150%/200% 時角落會跑出螢幕。`ProportionalScaler` 監聽分頁大小，等比例重算位置、大小、字體（改寫樣式表中的 `px`）、表格欄寬列高，最小 0.5 倍。
- `mainwindow._fit_to_screen` 再把畫面包進 `QScrollArea`；視窗放不下螢幕就最大化。
- 必須**在三個分頁建好之後**才建 scaler（它記下的是分頁調整後的位置大小）。
