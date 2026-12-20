@echo off
rem ============================================================
rem Double-click this file to change the item category "stock" to "new"
rem in local\shop.db (see migrate_stock_to_new.py for details).
rem
rem  - CLOSE the sales program first.
rem  - A backup is made first (local\backup\shop_before_stock_to_new_*.db).
rem  - If anything looks wrong, everything is rolled back.
rem  - Safe to run more than once.
rem
rem Keep this file pure ASCII (English only). The Windows console reads
rem .bat files in the system code page (Big5 on Traditional Chinese
rem Windows), so Chinese text saved as UTF-8 gets misread and parts of
rem comments are executed as commands.
rem ============================================================

rem Go to the folder this .bat file is in, so the .py file is found
rem no matter where the file was double-clicked from.
cd /d "%~dp0"

rem Find Python: try the "py -3" launcher first, then plain "python".
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (python --version >nul 2>nul && set "PY=python")
if not defined PY (
    echo Python was not found. Please run setup.bat in the program folder first.
    pause
    exit /b 1
)

rem Use UTF-8 in the console so Chinese text is shown correctly.
chcp 65001 >nul

rem The .py file only uses the standard library. It waits for Enter
rem before closing, so the result can be read.
%PY% migrate_stock_to_new.py
exit /b
