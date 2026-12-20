# 安裝 / 啟動 / 更新腳本（`scripts/` 與 `src/` 根目錄的 `.bat`）

> ⚠️ **本頁刻意寫得簡短。** 擁有者說明 `.bat` / `.command` 有些已過時，之後會自己修。修好後再補寫細節；在那之前不要把這裡的流程當成已驗證的事實，改腳本前先讀實際檔案。
> 回到 [INDEX.md](INDEX.md)。最後核對：commit `42e9af0`。

## 檔案地圖

| 檔案 | 平台 | 用途 |
|---|---|---|
| `setup.bat`（`src/`） | Windows | 新電腦：沒有 Python 就用 `winget` 裝 3.12，再 `pip install -r requirements.txt` |
| `start.bat`（`src/`） | Windows | 每天用：找 Python（`py -3` 或 `python`）→ 檢查套件 → `main.py`；異常結束才 `pause` |
| `update.bat`（`src/`） | Windows | 更新：把 `scripts/update.ps1` 複製到 `%TEMP%` 再執行（因為更新會覆蓋整個資料夾，包含它自己） |
| `scripts/update.ps1` | Windows | 更新的實際邏輯 |
| `scripts/setup.command`、`start.command`、`update.command` | macOS | 上面三個的 Mac 版；Mac 使用時要**複製到 `main.py` 旁邊** |
| `scripts/list_companies.py` / `.bat` | Windows | 唯讀（`mode=ro`）列出 `local/shop.db` 所有公司（編號、名稱、地址、結算日）。只用標準函式庫 |
| `scripts/create_local_config.py` / `.bat` / `.command` | Windows / macOS | 第一次雙擊：在 `local/` 產生 `local_config.txt`（設定範本，內容已是合法 JSON，含 `_說明` 備註欄位，程式讀設定時會忽略底線開頭的欄位）。使用者改完內容後**手動把副檔名 `.txt` 改成 `.json`**才生效。已有 `local_config.json` 或 `local_config.txt` 時不會蓋掉。只用標準函式庫；預設值（`export_dir`、`tax_rate`）是手動抄自 `app/paths.py`，那邊改了要同步。`.command` 可原地執行（不用複製到 `main.py` 旁邊），Mac 上可能需要 `chmod +x` |
| `merge/合併.bat` | Windows | 見 [merge.md](merge.md) |
| `使用說明.txt`（`src/`） | — | 給使用者看的每日/更新/合併操作說明（白話中文） |
| `requirements.txt` | — | `PyQt6`、`docxtpl`、`python-docx` |

## `update.ps1` 做什麼（依檔頭說明；未實測）

1. 下載 GitHub 上 main 分支的 zip（預設網址在腳本的 `-ZipUrl` 參數；`-ZipPath` 可改用本機 zip）到暫存資料夾，解壓；zip 內的程式在 **`src/` 子資料夾**（要有 `main.py`）。
2. 刪除舊的 `previous/`，把程式資料夾裡**所有東西**搬進 `previous/`（完整備份舊版）。
3. 放入新版；再把 `previous/local/`（`shop.db`、`backup/`、`local_config.json`）**整個複製回來**。
4. `pip install -r requirements.txt`。
5. 步驟 3~5 任何一步失敗 → 還原舊版。
- 使用者自己的資料一律放 `local/`，更新器才不會動到；新增資料檔請放這裡。
- 更新器**不做資料庫 migration**（見 [app-database.md](app-database.md)）。

## 撰寫腳本時的約束

- `.bat` / `.ps1` 必須**純 ASCII（英文）**：中文版 Windows 以 Big5/系統碼頁讀取，UTF-8 中文會被當成指令亂跑。
- `update.bat` 最後一行必須是單一行（cmd 逐行讀檔，檔案在執行中被替換）。
- `.command` 與 `.bat` / `.ps1` 邏輯要**手動保持同步**。
