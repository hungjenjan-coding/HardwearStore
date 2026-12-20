"""
create_local_config.py —— 產生本機設定檔的範本 local/local_config.txt

用法（平常雙擊 create_local_config.bat 就好；Mac 雙擊 create_local_config.command）：
    python scripts/create_local_config.py

流程：
    1. 第一次執行：在 local/ 裡產生 local_config.txt（內容是設定範本，已經是正確的 JSON 格式）
    2. 用記事本打開 local_config.txt，把想改的值改掉，存檔
    3. 把檔案的副檔名 .txt 改成 .json（檔名變成 local_config.json），程式下次開啟就會讀它
       （看不到副檔名：檔案總管上方「檢視」→ 勾選「副檔名」）

    為什麼不直接產生 .json：之後要靠人手改檔名，確認「已經改好了」才會生效；
    而且 .txt 用記事本一點兩下就能開，不會跳出「要用什麼程式開啟」。

安全規則：
    - 已經有 local_config.json（正在使用中）→ 什麼都不做，不會蓋掉
    - 已經有 local_config.txt（上次產生、還沒改好）→ 什麼都不做，不會蓋掉你改到一半的內容
    - 想重新產生範本：先把舊的 local_config.txt 刪掉或改名

設定欄位的意義與檢查規則見 app/paths.py（export_dir、tax_rate）。
欄位名開頭是底線（_說明…）的只是給人看的備註，程式會直接忽略。

只用 Python 標準函式庫，不需要先執行 setup.bat。
測試用：python scripts/create_local_config.py 某個資料夾   （改在指定資料夾裡產生，而不是 local/）
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent                  # scripts/
DEFAULT_LOCAL_DIR = HERE.parent / "local"               # 跟 app/paths.py 的 LOCAL_DIR 同一個位置

TXT_NAME = "local_config.txt"       # 產生的範本
JSON_NAME = "local_config.json"     # 程式真正讀的檔名（app/paths.py 的 LOCAL_CONFIG_PATH）

# 範本內容。預設值要跟 app/paths.py 一致（DEFAULT_EXPORT_DIR、DEFAULT_TAX_RATE）：
# 這裡寫的是「跟不寫一樣」的值，所以沒改就改檔名也不會有任何差別。
# 這支腳本不 import app/（只用標準函式庫），所以預設值是手動抄一份；paths.py 改了要回來改這裡。
TEMPLATE = {
    "_說明": "改完存檔，再把檔案的副檔名 .txt 改成 .json（檔名要剛好是 local_config.json）。不需要的欄位可以整行刪掉。",
    "export_dir": "~/Documents/HardwareStore匯出",
    "_export_dir說明": "Word 輸出資料夾。~ 代表目前使用者的資料夾，換電腦不用改；路徑不能用時會自動改用預設。",
    "tax_rate": 0.05,
    "_tax_rate說明": "營業稅率，寫成小數：0.05 代表 5%。要 0 以上、小於 1 的數字，寫錯會改用 0.05。只影響之後算出來的稅金。",
}


def build_text():
    """範本轉成要寫進檔案的文字（JSON，縮排 2 格，中文不跳脫）。"""
    return json.dumps(TEMPLATE, ensure_ascii=False, indent=2) + "\n"


def create(local_dir):
    """
    在 local_dir 產生 local_config.txt。
    輸出: (結果代號, 路徑)，結果代號是
          "created"      剛產生
          "json_exists"  已經有 local_config.json，沒做事
          "txt_exists"   已經有 local_config.txt，沒做事
    """
    json_path = local_dir / JSON_NAME
    txt_path = local_dir / TXT_NAME
    if json_path.exists():
        return "json_exists", json_path
    if txt_path.exists():
        return "txt_exists", txt_path

    local_dir.mkdir(parents=True, exist_ok=True)
    # utf-8-sig：開頭加 BOM，舊版記事本才不會把中文讀成亂碼；paths.py 讀設定檔時會自動處理 BOM
    # "x"：檔案已存在就報錯，不會蓋掉（上面已經檢查過，這裡是雙重保險）
    with open(txt_path, "x", encoding="utf-8-sig", newline="") as f:
        f.write(build_text().replace("\n", "\r\n"))   # 記事本用 Windows 換行才不會擠成一行
    return "created", txt_path


def main():
    local_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_LOCAL_DIR
    try:
        result, path = create(local_dir)
        if result == "json_exists":
            print(f"已經有設定檔了，沒有做任何事：\n  {path}")
            print("要修改設定，直接用記事本打開上面這個檔案改就好。")
        elif result == "txt_exists":
            print(f"範本已經產生過了，沒有蓋掉：\n  {path}")
            print(f"如果已經改好，請把它的副檔名 .txt 改成 .json（變成 {JSON_NAME}）。")
            print("想重新產生範本：先把這個 .txt 刪掉或改名，再執行一次。")
        else:
            print(f"已產生設定範本：\n  {path}")
            print()
            print("接下來：")
            print("  1. 用記事本打開上面這個檔案，把想改的值改掉，存檔")
            print(f"  2. 把檔案的副檔名 .txt 改成 .json（檔名變成 {JSON_NAME}）")
            print("     （看不到副檔名：檔案總管上方「檢視」→ 勾選「副檔名」）")
            print("  3. 關掉再重新打開銷貨系統，設定就會生效")
    except OSError as e:
        print(f"【無法產生設定範本】{e}")
    input("\n按 Enter 關閉視窗…")


if __name__ == "__main__":
    main()
