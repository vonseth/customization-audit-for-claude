"""Tests for tools/sample_data.py. Run: python3 -I tests/test_sample_data.py
Works on a copy of the page in a temporary folder; the real page is only read."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()
page = W / "audit-overview.html"


def tool(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


def sample(cmd):
    return tool("sample_data.py", cmd, page)


# an empty page, whatever data the real page holds
shutil.copyfile(ROOT / "audit-overview.html", page)
(W / "empty.json").write_text("{}", encoding="utf-8")
assert tool("import_data.py", W / "empty.json", "--replace", page)[0] == 0
assert sample("remove")[0] == 0
empty = page.read_bytes()

rc, out = sample("status")
assert rc == 0 and "no sample data loaded" in out and page.read_bytes() == empty, out
rc, out = sample("load")
loaded = page.read_bytes()
assert rc == 0 and b"notes-sync" in loaded and loaded != empty, out
rc, out = sample("status")
assert rc == 0 and out.strip() == "sample data is loaded" and page.read_bytes() == loaded, out
assert sample("load")[0] == 0 and page.read_bytes() == loaded  # loading twice changes nothing
rc, out = sample("remove")
assert rc == 0 and page.read_bytes() == empty, "not the same page as before"

# real data: both commands refuse
(W / "real.json").write_text(json.dumps({"plugins": [{"name": "mine", "source": "local", "status": "installed"}]}), encoding="utf-8")
assert tool("import_data.py", W / "real.json", page)[0] == 0
real = page.read_bytes()
for cmd in ("load", "remove"):
    rc, out = sample(cmd)
    assert rc == 1 and "real data" in out and page.read_bytes() == real, (cmd, out)
assert "no sample data loaded" in sample("status")[1]

print("test_sample_data: OK")
