"""Tests for tools/sample_data.py. Run: python3 -I tests/test_sample_data.py
Works on a copy of the page in a temporary folder; the real page is only read."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from importlib import util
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


# the sample texts of the calls: German "1 Aufruf" / "<n> Aufrufe" for English "1 call" / "<n> calls"
SAMPLE = json.loads((ROOT / "examples" / "sample-data.json").read_text(encoding="utf-8"))
calls = [(r["usage"], re.fullmatch(r"(\d+) calls?", r["usage"]["en"])) for b in ("plugins", "mcp") for r in SAMPLE[b]
         if isinstance(r.get("usage"), dict) and re.fullmatch(r"\d+ calls?", r["usage"]["en"])]
assert calls
for usage, m in calls:
    assert usage["de"] == "%s %s" % (m.group(1), "Aufruf" if m.group(1) == "1" else "Aufrufe"), usage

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

# ---- the data in audit-data.json next to the page: load, remove and status use only that file
spec = util.spec_from_file_location("sample_data", str(ROOT / "tools" / "sample_data.py"))
sd = util.module_from_spec(spec)
spec.loader.exec_module(sd)
data = W / "audit-data.json"
page.write_bytes(empty)
data.write_text(sd.data_text(sd.EMPTY), encoding="utf-8")
assert "no sample data loaded" in sample("status")[1]
rc, out = sample("load")
assert rc == 0 and sd.is_sample(sd.load_blocks(str(page))) and b"notes-sync" in page.read_bytes(), out
assert sd.read_blocks(sd.read_text(str(page))) == sd.EMPTY and sample("status")[1].strip() == "sample data is loaded"
assert sample("remove")[0] == 0 and page.read_bytes() == empty and data.read_text(encoding="utf-8") == sd.data_text(sd.EMPTY)
data.write_text(sd.data_text(dict(sd.EMPTY, plugins=[{"name": "mine", "source": "local", "status": "installed"}])), encoding="utf-8")
before = data.read_bytes()
for cmd in ("load", "remove"):
    rc, out = sample(cmd)
    assert rc == 1 and "real data" in out and (data.read_bytes(), page.read_bytes()) == (before, empty), (cmd, out)
assert "no sample data loaded" in sample("status")[1]

# both sources: a failed build puts everything back
bad = dict(sd.EMPTY, plugins=[{"name": "x", "source": "nonsense", "status": "installed"}])
for with_file in (True, False):
    if not with_file:
        data.unlink()
    before = {p.name: p.read_bytes() for p in (page, data) if p.exists()}
    rc, out = sd.save_blocks(str(page), bad)
    assert rc == 1 and "ERROR" in out and before == {p.name: p.read_bytes() for p in (page, data) if p.exists()}, out
    rc, out = sd.save_blocks(str(page), dict(sd.EMPTY, **{"open-items": ["one </script>"]}))
    assert rc == 0 and sd.load_blocks(str(page))["open-items"] == ["one </script>"] and data.exists() == with_file, out

# a damaged data file is an error and never "no data"; only the block history may be missing
good = {k: v for k, v in sd.EMPTY.items() if k != "history"}
data.write_text(json.dumps(good), encoding="utf-8")
assert sd.load_blocks(str(page)) == sd.EMPTY
page_before = page.read_bytes()
for text, needle in (("{", "cannot read"), ("[]", "JSON object"), (json.dumps(dict(good, x=1)), "unknown block(s): x"),
                     (json.dumps({k: v for k, v in good.items() if k != "mcp"}), "missing block(s): mcp")):
    data.write_text(text, encoding="utf-8")
    for cmd in ("load", "remove", "status"):
        rc, out = sample(cmd)
        assert rc == 1 and needle in out and "Traceback" not in out, (cmd, out)
    assert data.read_text(encoding="utf-8") == text and page.read_bytes() == page_before

print("test_sample_data: OK")
