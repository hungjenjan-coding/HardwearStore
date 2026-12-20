#!/bin/bash
# ============================================================
# create_local_config.command - double-click this file to create the settings
# template local/local_config.txt (first click only; it never overwrites).
# Then edit it and rename the extension .txt to .json
# so the file is called local_config.json.
# (macOS version of create_local_config.bat)
#
# Unlike the other .command files, this one works where it is (in the "scripts"
# folder): create_local_config.py finds the local folder by itself.
# It only uses the standard library, so setup.command is not needed first.
# If double-clicking does nothing, run once in Terminal:  chmod +x create_local_config.command
# ============================================================

pause() {
    echo
    read -n 1 -s -r -p "Press any key to close this window..."
    echo
}

# Go to the folder this file is in, so create_local_config.py is found
# no matter where the file was double-clicked from.
cd "$(dirname "$0")" || exit 1

# Use the Python that setup.command prepared (.venv) if it exists,
# otherwise the system python3.
PY="../.venv/bin/python"
if [ ! -x "$PY" ]; then
    PY="python3"
fi
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "Python was not found. Please run setup.command in the program folder first."
    pause
    exit 1
fi

# The script waits for Enter before closing, so the output can be read.
"$PY" create_local_config.py
exit $?
