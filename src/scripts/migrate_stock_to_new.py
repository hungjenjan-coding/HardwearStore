"""
migrate_stock_to_new.py —— 把 shop.db 裡品項的分類「庫存」全部改成「新品」

為什麼要有這支腳本：
    order_items.source 有 CHECK (source IN ('加工', '庫存')) 限制，SQLite 不能直接改限制，
    所以要把 order_items 整張表重建成 CHECK (source IN ('加工', '新品'))，
    同時把每一筆 source = '庫存' 的資料改成 '新品'。
    只動 order_items 這一張表，其他表（公司、單頭、佇列…）原封不動。

用法（平常雙擊 migrate_stock_to_new.bat 就好）：
    python scripts/migrate_stock_to_new.py                  改 local/shop.db
    python scripts/migrate_stock_to_new.py 某個.db          改指定的資料庫（測試用）
    python scripts/migrate_stock_to_new.py --dry-run        只演練：在暫存的副本上做一遍並驗證，不動真正的資料庫
    python scripts/migrate_stock_to_new.py --yes            不要停下來問「程式關了嗎」（自動化、測試用）

做之前一定要先關掉銷貨系統。更新程式（update.bat）之前或之後都可以跑，
但新版程式遇到還沒改的資料庫會拒絕開啟，所以更新完一定要跑一次。

安全措施：
    1. 動手前先用 SQLite 的 backup 功能備份一份到 local/backup/shop_before_stock_to_new_時間.db
       （這個檔名不會被「開程式自動刪 7 天前備份」的機制刪掉，要手動刪）。
    2. 整個修改在一個交易裡：中途任何一步出錯、或事後驗證不吻合，全部還原，資料庫維持原樣。
    3. 提交（commit）之前逐項驗證：品項總數不變、「庫存」筆數 = 新「新品」筆數、「加工」和空白的筆數不變、
       每一筆的其他欄位完全一樣（用雜湊比對）、編號計數器（下一個 item_id）不變、其他表的結構不變、
       外鍵檢查沒有問題。
    4. 重複執行沒有關係：已經改過的資料庫會直接說「不用改」。

只用 Python 標準函式庫，不需要先執行 setup.bat。
"""

import hashlib
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent                      # scripts/
LOCAL_DIR = HERE.parent / "local"                           # 跟 app/paths.py 的 LOCAL_DIR 同一個位置
DEFAULT_DB = LOCAL_DIR / "shop.db"
BACKUP_PREFIX = "shop_before_stock_to_new_"                 # 刻意不是 shop_時間.db，自動清理舊備份時不會動它

OLD_TEXT = "庫存"
NEW_TEXT = "新品"

# order_items 的欄位（順序要跟資料庫裡一樣；不一樣代表是別的版本，停下來不動）
COLUMNS = ["item_id", "order_id", "item_name", "outer_diameter", "thickness", "angle",
           "inner_diameter", "teeth", "quantity", "unit_price", "amount", "note", "source"]
OTHER_COLUMNS = [c for c in COLUMNS if c != "source"]       # 驗證「其他欄位完全一樣」用

# 新的 order_items 結構：跟 app/database.py 的 _create_tables 一樣，只有 CHECK 從 '庫存' 換成 '新品'
NEW_ORDER_ITEMS_SQL = f"""
    CREATE TABLE order_items (
        item_id        INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id       INTEGER NOT NULL,
        item_name      TEXT NOT NULL,
        outer_diameter REAL,     -- 外徑
        thickness      REAL,     -- 厚度
        angle          REAL,     -- 角度
        inner_diameter REAL,     -- 內徑
        teeth          INTEGER,  -- 齒數
        -- 數量、金額都是整數（台幣不會有小數）
        quantity       INTEGER NOT NULL DEFAULT 1,
        unit_price     INTEGER NOT NULL,
        amount         INTEGER NOT NULL,
        note           TEXT,
        -- 加工 / 新品（給數據分析用）；NULL = 不算（稅金、運費）
        source         TEXT CHECK (source IN ('加工', '{NEW_TEXT}')),
        FOREIGN KEY (order_id) REFERENCES sales_orders(order_id)
    )
"""


class MigrationError(Exception):
    """可以預期的失敗（欄位不一樣、驗證不吻合…），訊息直接顯示給使用者看。資料庫保證沒被改到。"""


# ============================================================
# 小工具
# ============================================================

def order_items_sql(conn):
    """order_items 目前的 CREATE TABLE 文字；沒有這張表回傳 None"""
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'order_items'").fetchone()
    return row[0] if row else None


def other_schema(conn):
    """除了 order_items 以外，所有資料表 / 索引的結構文字（改前改後要一模一樣）"""
    return conn.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master "
        "WHERE name NOT IN ('order_items', 'order_items_old') AND tbl_name NOT IN ('order_items', 'order_items_old') "
        "ORDER BY type, name").fetchall()


def source_counts(conn, table="order_items"):
    """{分類: 筆數}，空白（NULL）的 key 是 None"""
    return dict(conn.execute(f"SELECT source, COUNT(*) FROM {table} GROUP BY source").fetchall())


def other_columns_hash(conn, table="order_items"):
    """每一筆（依 item_id 排序）除了 source 以外所有欄位的雜湊；改前改後相同 = 其他欄位完全沒變"""
    digest = hashlib.sha256()
    for row in conn.execute(f"SELECT {', '.join(OTHER_COLUMNS)} FROM {table} ORDER BY item_id"):
        digest.update(repr(row).encode("utf-8"))
    return digest.hexdigest()


def sequence_of(conn, table):
    """AUTOINCREMENT 的計數器（下一個編號是它 + 1）；沒有紀錄回傳 None"""
    row = conn.execute("SELECT seq FROM sqlite_sequence WHERE name = ?", (table,)).fetchone()
    return row[0] if row else None


def open_database(path):
    """
    開啟資料庫準備修改。isolation_level=None：交易由我們自己用 BEGIN / COMMIT 控制，
    sqlite3 模組不要偷偷開交易，才能確定 DDL（改結構）也在同一個交易裡。
    外鍵檢查先關掉（重建表的標準做法），最後用 foreign_key_check 自己驗證。
    """
    conn = sqlite3.connect(path, timeout=5, isolation_level=None)
    conn.execute("PRAGMA foreign_keys = OFF")
    return conn


# ============================================================
# 備份
# ============================================================

def make_backup(db_path):
    """
    動手前備份。用 SQLite 的 backup 功能（不是直接複製檔案），並確認備份能開、筆數一樣。
    輸出: 備份檔的 Path
    """
    # 備份放在這個資料庫旁邊的 backup/（預設的 local/shop.db 就是 local/backup/，跟開程式自動備份同一處）
    backup_dir = db_path.parent / "backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = backup_dir / f"{BACKUP_PREFIX}{stamp}.db"
    if out_path.exists():
        raise MigrationError(f"備份檔已經存在：{out_path}（請等一秒再試）")

    src = sqlite3.connect(db_path)
    dst = sqlite3.connect(out_path)
    try:
        src.backup(dst)
        want = src.execute("SELECT COUNT(*) FROM order_items").fetchone()[0]
        got = dst.execute("SELECT COUNT(*) FROM order_items").fetchone()[0]
        ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        dst.close()
        src.close()
    if want != got or ok != "ok":
        out_path.unlink(missing_ok=True)
        raise MigrationError("備份驗證失敗（筆數不一樣或備份檔有問題），沒有動資料庫。")
    return out_path


# ============================================================
# 遷移本體
# ============================================================

def migrate(db_path):
    """
    把 db_path 這個資料庫的 order_items 重建成新結構，並把「庫存」改成「新品」。
    輸出: dict，說明做了什麼：
        {"status": "done" / "already", "total": 總筆數, "converted": 改了幾筆, "counts": 改後各分類筆數}
    失敗丟 MigrationError，資料庫保證維持原樣（整個修改在一個交易裡，出錯就 ROLLBACK）。
    """
    conn = open_database(db_path)
    try:
        # ---- 改之前先看清楚現在的樣子 ----
        sql = order_items_sql(conn)
        if sql is None:
            raise MigrationError("這個資料庫裡沒有 order_items 這張表，不是銷貨系統的資料庫？")
        columns = [r[1] for r in conn.execute("PRAGMA table_info(order_items)")]
        if columns != COLUMNS:
            raise MigrationError(
                "order_items 的欄位跟預期的不一樣（可能是別的版本建的），為了安全沒有動它。\n"
                f"  預期：{', '.join(COLUMNS)}\n  實際：{', '.join(columns)}")

        if f"'{OLD_TEXT}'" not in sql:
            # 結構已經是新的。再確認沒有殘留的「庫存」（有 CHECK 擋著不可能，保險起見）
            leftover = conn.execute("SELECT COUNT(*) FROM order_items WHERE source = ?", (OLD_TEXT,)).fetchone()[0]
            if leftover:
                raise MigrationError(f"結構已經是新的，卻還有 {leftover} 筆「{OLD_TEXT}」，請找人檢查。")
            return {"status": "already", "total": conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0],
                    "converted": 0, "counts": source_counts(conn)}

        # ---- 改之前的各項數字（改完要拿來比對）----
        before_total = conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0]
        before_counts = source_counts(conn)
        before_hash = other_columns_hash(conn)
        before_seq = sequence_of(conn, "order_items")
        before_schema = other_schema(conn)
        stock_rows = before_counts.get(OLD_TEXT, 0)
        unexpected = set(before_counts) - {None, "加工", OLD_TEXT}
        if unexpected:
            raise MigrationError(f"order_items.source 有預期以外的值：{sorted(unexpected)}，為了安全沒有動它。")

        # ---- 開始修改（一個交易）----
        # BEGIN IMMEDIATE：馬上取得寫入鎖；別的程式（例如沒關的銷貨系統）正在寫的話會在這裡等 5 秒後失敗
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as e:
            raise MigrationError(f"資料庫正被別的程式使用（{e}）。請先關掉銷貨系統再試一次。")
        try:
            conn.execute("ALTER TABLE order_items RENAME TO order_items_old")
            conn.execute(NEW_ORDER_ITEMS_SQL)
            conn.execute(
                f"INSERT INTO order_items ({', '.join(COLUMNS)}) "
                f"SELECT {', '.join(OTHER_COLUMNS)}, "
                f"CASE WHEN source = ? THEN ? ELSE source END FROM order_items_old ORDER BY item_id",
                (OLD_TEXT, NEW_TEXT))
            conn.execute("DROP TABLE order_items_old")

            # AUTOINCREMENT 的計數器：刪過品項的話，計數器會比現有最大的 item_id 大。
            # 重建表會讓計數器掉回現有最大值，這裡設回原本的，才不會把用過的編號再發一次
            if before_seq is not None:
                if sequence_of(conn, "order_items") is None:
                    conn.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('order_items', ?)", (before_seq,))
                else:
                    conn.execute("UPDATE sqlite_sequence SET seq = ? WHERE name = 'order_items'", (before_seq,))

            # ---- 提交前逐項驗證，任何一項不吻合就丟錯 → 外層 ROLLBACK ----
            problems = []
            after_total = conn.execute("SELECT COUNT(*) FROM order_items").fetchone()[0]
            after_counts = source_counts(conn)
            if after_total != before_total:
                problems.append(f"品項總數不一樣：改前 {before_total}、改後 {after_total}")
            if after_counts.get(OLD_TEXT, 0) != 0:
                problems.append(f"還剩 {after_counts[OLD_TEXT]} 筆「{OLD_TEXT}」")
            if after_counts.get(NEW_TEXT, 0) != stock_rows:
                problems.append(f"「{NEW_TEXT}」應該有 {stock_rows} 筆，實際 {after_counts.get(NEW_TEXT, 0)} 筆")
            for key in ("加工", None):
                if after_counts.get(key, 0) != before_counts.get(key, 0):
                    problems.append(f"「{key if key else '空白'}」的筆數變了：{before_counts.get(key, 0)} → {after_counts.get(key, 0)}")
            if other_columns_hash(conn) != before_hash:
                problems.append("品項的其他欄位（品名、數量、單價、備註…）跟改前不完全一樣")
            if sequence_of(conn, "order_items") != before_seq:
                problems.append(f"編號計數器變了：{before_seq} → {sequence_of(conn, 'order_items')}")
            if other_schema(conn) != before_schema:
                problems.append("其他資料表的結構被動到了")
            bad_fk = conn.execute("PRAGMA foreign_key_check").fetchall()
            if bad_fk:
                problems.append(f"外鍵檢查有 {len(bad_fk)} 筆問題")
            if problems:
                raise MigrationError("驗證沒通過，已全部還原，資料庫維持原樣：\n  - " + "\n  - ".join(problems))

            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise

        # 提交後再整體檢查一次
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise MigrationError("改完之後的資料庫完整性檢查沒通過！請用 local/backup/ 裡的備份還原。")
        return {"status": "done", "total": after_total, "converted": stock_rows, "counts": after_counts}
    except sqlite3.Error as e:
        raise MigrationError(f"資料庫錯誤：{e}\n資料庫沒有被改到（整個修改在交易裡，已還原）。")
    finally:
        conn.close()


# ============================================================
# 執行
# ============================================================

def describe_counts(counts):
    """{分類: 筆數} → 一行文字"""
    names = {None: "空白（稅金、運費）"}
    return "、".join(f"{names.get(k, k)} {n} 筆" for k, n in sorted(counts.items(), key=lambda kv: str(kv[0])))


def dry_run(db_path):
    """在暫存資料夾的副本上做一遍（含驗證），真正的資料庫不會被動到"""
    with tempfile.TemporaryDirectory() as tmp:
        copy_path = Path(tmp) / "dry_run.db"
        src = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
        dst = sqlite3.connect(copy_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        return migrate(copy_path)


def main():
    # 黑視窗的編碼萬一不是 UTF-8，無法顯示的字改印 ?，不要整個程式當掉
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    args = sys.argv[1:]
    is_dry_run = "--dry-run" in args
    assume_yes = "--yes" in args
    paths = [a for a in args if not a.startswith("--")]
    db_path = Path(paths[0]).resolve() if paths else DEFAULT_DB

    if not db_path.is_file():
        print(f"找不到資料庫：{db_path}")
        return 1
    print(f"資料庫：{db_path}")

    try:
        if is_dry_run:
            print("【演練模式】在暫存的副本上做一遍，真正的資料庫不會被動到。")
            result = dry_run(db_path)
        else:
            if not assume_yes:
                print("\n請先確認「銷貨系統」已經關掉。")
                input("確認關好了，按 Enter 開始（直接關掉這個視窗 = 取消）：")
            # 先看一眼要不要做：已經改過就不用備份、不用動
            probe = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
            try:
                sql = order_items_sql(probe)
            finally:
                probe.close()
            if sql is not None and f"'{OLD_TEXT}'" not in sql:
                result = migrate(db_path)       # 會回傳 already，不會動資料庫
            else:
                backup = make_backup(db_path)
                print(f"已備份：{backup}")
                result = migrate(db_path)
    except MigrationError as e:
        print(f"\n失敗：{e}")
        return 1
    except sqlite3.Error as e:
        print(f"\n失敗：資料庫錯誤：{e}")
        return 1

    print()
    if result["status"] == "already":
        print(f"這個資料庫已經是「{NEW_TEXT}」了，不用改。（共 {result['total']} 筆品項：{describe_counts(result['counts'])}）")
    else:
        done = "演練完成（真正的資料庫沒有被動到）" if is_dry_run else "完成"
        print(f"{done}：{result['converted']} 筆「{OLD_TEXT}」→「{NEW_TEXT}」。")
        print(f"共 {result['total']} 筆品項，改後：{describe_counts(result['counts'])}。")
        print("驗證全部通過：筆數、其他欄位、編號計數器、其他資料表、外鍵都沒有變。")
    return 0


if __name__ == "__main__":
    code = main()
    if "--yes" not in sys.argv and "--dry-run" not in sys.argv:
        input("\n按 Enter 關閉視窗：")
    sys.exit(code)
