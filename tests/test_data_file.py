"""Every tool with the data in audit-data.json next to the page. Run: python3 -I tests/test_data_file.py
The data blocks inside the page must stay empty. Works in temporary folders; the real page is only read.
(sample_data.py and setup_data.py have their own tests.)"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
sys.path.insert(0, str(ROOT / "tools"))
import sample_data as sd  # noqa: E402

TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()
SAMPLE = json.loads((ROOT / "examples" / "sample-data.json").read_text(encoding="utf-8"))
REAL = sd.SCHEMA.migrate(dict(SAMPLE, meta={"as_of": "2026-03-01"}), 0)
TEMPLATE = sd.write_blocks((ROOT / "audit-overview.html").read_text(encoding="utf-8"), sd.EMPTY)
n = 0


def run(script, *args):
    env = dict(os.environ, CUSTOMIZATION_AUDIT_HOME=str(W / "home"))
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", env=env, cwd=str(W))
    assert "Traceback" not in p.stderr, p.stderr
    return p.returncode, p.stdout + p.stderr


def folder(blocks):
    global n
    n += 1
    d = W / ("case%d" % n)
    (d / "reports").mkdir(parents=True)
    page, data = d / "audit-overview.html", d / "audit-data.json"
    page.write_text(TEMPLATE, encoding="utf-8")
    data.write_text(sd.data_text(blocks), encoding="utf-8")
    assert run("build_overview.py", page)[0] == 0
    return page, data


def checked(page):
    """The data; the blocks in the page are empty and the page is up to date."""
    assert sd.read_blocks(page.read_text(encoding="utf-8")) == sd.EMPTY
    rc, out = run("check_overview.py", page)
    assert rc == 0, out
    return sd.load_blocks(str(page))


def state(page):
    return {p.relative_to(page.parent).as_posix(): p.read_bytes() for p in page.parent.rglob("*") if p.is_file()}


# ---- build: the same visible page as from the blocks; a second run changes nothing; the data file is never written
page, data = folder(REAL)
inside = W / "inside" / "audit-overview.html"
inside.parent.mkdir()
inside.write_text(sd.write_blocks(TEMPLATE, REAL), encoding="utf-8")
assert run("build_overview.py", inside)[0] == 0
assert sd.write_blocks(inside.read_text(encoding="utf-8"), sd.EMPTY) == page.read_text(encoding="utf-8")
assert data.read_text(encoding="utf-8") == sd.data_text(REAL) and checked(page) == REAL
rc, out = run("build_overview.py", page)
assert rc == 0 and "unchanged" in out, out
before = state(page)
data.write_text("{", encoding="utf-8")
for script in ("build_overview.py", "check_overview.py", "diff_inventory.py"):
    rc, out = run(script, page)
    assert rc in (1, 2) and "cannot read" in out and page.read_bytes() == before["audit-overview.html"], (script, out)
data.write_bytes(before["audit-data.json"])
data.write_text(sd.data_text(dict(REAL, **{"open-items": ["new item"]})), encoding="utf-8")
rc, out = run("check_overview.py", page)
assert rc == 1 and "out of date" in out, out            # the check sees that the page was not built

# ---- import and export
page, data = folder(sd.EMPTY)
source = W / "source.json"
source.write_text(json.dumps(REAL), encoding="utf-8")
rc, out = run("import_data.py", source, page)
assert rc == 0 and checked(page) == REAL, out
before = state(page)
rc, out = run("import_data.py", source, page)
assert rc == 1 and "already holds data" in out and state(page) == before
(W / "bad.json").write_text(json.dumps({"plugins": [{"name": "x", "source": "nonsense", "status": "installed"}]}), encoding="utf-8")
rc, out = run("import_data.py", W / "bad.json", "--replace", page)
assert rc == 1 and "nothing was changed" in out and state(page) == before, out
rc, out = run("import_data.py", "--export", W / "export.json", page)
assert rc == 0 and json.loads((W / "export.json").read_text(encoding="utf-8")) == REAL, out
for dest in (page, data, page.parent / "Audit-Data.json", W / "audit-data.json"):
    rc, out = run("import_data.py", "--export", dest, "--force", page)
    assert rc == 1 and "must not be" in out and state(page) == before, (dest, out)
data.unlink()                                             # only setup_data.py creates the file
rc, out = run("import_data.py", "--export", data, "--force", page)
assert rc == 1 and not data.exists(), out

# ---- history
page, data = folder(REAL)
rc, out = run("history.py", "snapshot", "--date", "2026-04-01", "--note", "mine", page)
assert rc == 0 and checked(page)["history"][-1]["date"] == "2026-04-01", out
assert "2026-04-01" in run("history.py", "list", page)[1]

real_file = W / "real-data.json"                          # a link as data file is refused, not replaced
data.replace(real_file)
data.symlink_to(real_file)
before = real_file.read_bytes()
rc, out = run("history.py", "snapshot", "--date", "2026-05-01", page)
assert rc == 1 and "symbolic link" in out and data.is_symlink() and real_file.read_bytes() == before, out
page, data = folder(sd.EMPTY)                             # data file without a page: a clear message
page.unlink()
rc, out = run("sample_data.py", "load", page)
assert rc == 1 and "was not found" in out and sd.load_blocks(str(page)) == sd.EMPTY, out
data.write_text("[" * 100000, encoding="utf-8")
assert run("sample_data.py", "status", page)[0] == 1

# ---- mcp_cost
page, data = folder(REAL)
name = next(r["name"] for r in REAL["mcp"] if r["status"] == "connected")
text = "MCP tools 1.800 1,8 %\nMCP server instructions 620 0,1 %\nMCP-Tools 777 1\n" + name + " \u00b7 Do it 777\n"
(W / "context.txt").write_text(text, encoding="utf-8")
rc, out = run("mcp_cost.py", W / "context.txt", "--write", page, "--date", "2026-04-02", "--no-resolve")
now = checked(page)
assert rc == 0 and now["tokens"]["mcp"]["permanent"] == 2420, out
assert next(r for r in now["mcp"] if r["name"] == name)["context_tokens"] == 777, out
page, data = folder(sd.EMPTY)
before = state(page)
rc, out = run("mcp_cost.py", W / "context.txt", "--write", page, "--no-resolve")
assert rc == 1 and str(data) in out and state(page) == before, out

# ---- decide: data, page, report and notes together; a failure puts all of them back
page, data = folder(REAL)
name = next(r["name"] for r in REAL["plugins"] if r["status"] == "installed" and r["source"] == "local")
rc, out = run("decide.py", name, "keep", "--reason", "used daily", "--block", "plugins", "--page", page)
assert rc == 0 and next(r for r in checked(page)["plugins"] if r["name"] == name)["recommendation"] == "used daily", out
assert "used daily" in (page.parent / "notes.md").read_text(encoding="utf-8")
broken = json.loads(json.dumps(REAL))
next(r for r in broken["plugins"] if r["status"] == "installed" and r["name"] != name)["purpose"] = "x" * 91
page, data = folder(broken)                               # builds, but the check fails
before = state(page)
rc, out = run("decide.py", name, "keep", "--reason", "used daily", "--block", "plugins", "--page", page)
assert rc == 1 and "limit 90" in out and state(page) == before, out
data.write_text("{", encoding="utf-8")
rc, out = run("decide.py", name, "keep", "--reason", "x", "--page", page)
assert rc == 1 and "cannot read" in out and "Nothing was changed" in out, out

# ---- diff: compares with the data file
page, data = folder(REAL)
rc, out = run("diff_inventory.py", page)
assert rc == 1 and name in out and "no audit data yet" not in out, out

shutil.rmtree(W / "home", ignore_errors=True)
print("test_data_file: OK")
