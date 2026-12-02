#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1
if ! python3 -c "import tkinter" 2>/dev/null; then
    echo "Python 3 com Tkinter não encontrado. No Debian/Ubuntu: sudo apt install python3-tk" >&2
    exit 1
fi
exec python3 gitdesk.py
