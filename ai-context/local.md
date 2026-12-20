# `local/`：這台電腦自己的資料

對應 `src/local/`。回到 [INDEX.md](INDEX.md)。最後核對：commit `42e9af0`。

**不要把這個資料夾裡的資料內容讀進對話或寫進文件**——`shop.db` 是店家的真實客戶與銷貨資料。需要結構時看 [app-database.md](app-database.md)。

## 內容

| 路徑 | 說明 |
|---|---|
| `local/shop.db` | SQLite 資料庫。第一次執行時由 `init_db()` 自動建立 |
| `local/backup/shop_YYYYMMDD_HHMMSS.db` | 每次開程式自動備份，保留 7 天（`app/backup.py`） |
| `local/local_config.json` | 本機設定，可有可無。雙擊 `scripts/create_local_config.bat`（Mac：`.command`）會先產生 `local_config.txt` 範本，改完內容後手動把 `.txt` 改成 `.json` 才生效（見 [scripts.md](scripts.md)）。支援 `"export_dir"`（Word 輸出資料夾，可寫 `~/Desktop` 或含環境變數）、`"tax_rate"`（稅率，小數，預設 0.05）。例：`{"export_dir": "~/Desktop", "tax_rate": 0.05}` |

## 規則

- **不進 git**：`.gitignore` 忽略 `*.db` 與 `src/local/`。
- **更新器保留整個 `local/`**（見 [scripts.md](scripts.md)）；所以新的「使用者自己的資料檔」一律放這裡，並在 `app/paths.py` 加路徑常數。
- 路徑只從 `app/paths.py` 取（`DB_PATH`、`BACKUP_DIR`、`LOCAL_CONFIG_PATH`），不要在別處硬寫。
- `paths.py` 在 import 時就會建立 `local/` 與輸出資料夾。
- 設定檔壞掉或欄位無效 → 靜默退回預設，不會讓程式打不開。
- 還原資料：關程式 → 把 `backup/` 裡想要的檔複製到 `local/` → 改名 `shop.db` 蓋掉。
- 合併兩台電腦的資料：見 [merge.md](merge.md)。
