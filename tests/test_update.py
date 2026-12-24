"""Tests for tools/update.py, which only points to the plugin. Run: python3 -I tests/test_update.py
Works on a copy of tools/ in a temp dir with a fake home (CUSTOMIZATION_AUDIT_HOME)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()
COPY, HOME = W / "old copy", W / "home"
HOME.mkdir()
shutil.copytree(ROOT / "tools", COPY / "tools", ignore=shutil.ignore_patterns("__pycache__"))
STATE = COPY / ".update-state.json"


def snap():
    return {p.relative_to(W).as_posix(): p.read_bytes() if p.is_file() else None for p in W.rglob("*")}


def run(*args):
    before = snap()
    p = subprocess.run([sys.executable, "-I", str(COPY / "tools" / "update.py")] + list(args), capture_output=True,
                       text=True, stdin=subprocess.DEVNULL, env=dict(os.environ, CUSTOMIZATION_AUDIT_HOME=str(HOME)))
    assert p.returncode == 0 and p.stderr == "", (args, p.stdout, p.stderr)
    assert snap() == before, "something was written"
    return p.stdout


# every call, also the commands of the former updater, prints the same
out = run()
assert "claude plugin install customization-audit@customization-audit" in out, out
assert "/customization-audit:audit --from %s\n" % COPY in out and "backup.py" not in out, out
for args in (["check"], ["apply"], ["apply", "x.zip", "--yes"], ["rollback", "--yes"], ["migrate"], ["--help"], ["bogus"]):
    assert run(*args) == out, args

# after an earlier update: backup folder, command and the note on added files
name = "before-update-1-4-3-to-2-0-0-2026-12-24"
STATE.write_text(json.dumps({"backup": name, "from": "1.4.3", "to": "2.0.0", "date": "2026-12-24"}), encoding="utf-8")
out2 = run("rollback")
assert out2.startswith(out) and "1.4.3 to 2.0.0" in out2, out2
assert str(HOME / ".claude" / "backups" / name) in out2 and "python3 -I tools/backup.py restore %s\n" % name in out2, out2
assert "Files that were added since the update stay" in out2 and "path the folder had" in out2 and "are reverted" in out2, out2

# an unusable state file is ignored
for bad in ("", "[]", "{}", '{"backup": 1}', '{"backup": ""}'):
    STATE.write_text(bad, encoding="utf-8")
    assert run() == out, bad

# no network
source = (ROOT / "tools" / "update.py").read_text(encoding="utf-8")
assert not re.search(r"urllib|http\.client|socket|https?://", source)
print("test_update: OK")
