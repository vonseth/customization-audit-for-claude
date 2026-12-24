#!/usr/bin/env python3
"""Copies of this project are no longer updated: since version 2.0.0 it is a plugin.

Usage:
    python3 -I tools/update.py

Whatever you pass, this tool only prints how to install the plugin and how to move the data of this copy into it.
If this copy was updated before (.update-state.json), it also prints how to restore the backup made at that time.
It changes nothing and uses no network. Exit code 0. Standard library only, Python 3.9+.
"""
# Do not delete this file: the update.py of older copies refuses a release without it.
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # leave no __pycache__ folder behind in the copy
HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import backup  # noqa: E402

ROOT = HERE.parent
STATE = ".update-state.json"
MOVE = """This copy of the project is no longer updated: since version 2.0.0 the project is a plugin.
Nothing was changed.

1. Install the plugin:
     claude plugin marketplace add vonseth/customization-audit-for-claude
     claude plugin install customization-audit@customization-audit
2. Move your data: start a new Claude Code session in any folder and type
     /customization-audit:audit --from %s
   This folder is only read. Delete it yourself when you have checked the result."""
RESTORE = """
The last update of this copy (%s to %s) made a full backup of the project folder:
     %s
To return to the state before that update:
     python3 -I tools/backup.py restore %s
It shows what it writes and asks first. The files go back to the path the folder had at that time, also if you
moved or renamed it since. Changes made since the update are reverted (the current state is saved in a backup
first). Files that were added since the update stay where they are."""


def last_update(root):
    """The entry of the last update of this copy, or None."""
    try:
        st = json.loads((root / STATE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return st if isinstance(st, dict) and isinstance(st.get("backup"), str) and st["backup"] else None


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    print(MOVE % ROOT)
    st = last_update(ROOT)
    if st:
        name = st["backup"]
        print(RESTORE % (st.get("from") or "unknown", st.get("to") or "unknown", backup.backups_dir() / name, name))
    return 0


if __name__ == "__main__":
    sys.exit(main())
