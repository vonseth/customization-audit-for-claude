"""Tests for tools/build_overview.py. Run: python3 -I tests/test_build_overview.py
Works on pages in a temporary folder; the real page is only read."""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()


def load(name):
    spec = importlib.util.spec_from_file_location(name, str(ROOT / "tools" / (name + ".py")))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sd = load("sample_data")
TEMPLATE = (ROOT / "audit-overview.html").read_bytes().decode("utf-8")
SAMPLE = json.loads((ROOT / "examples" / "sample-data.json").read_text(encoding="utf-8"))
SAMPLE = sd.SCHEMA.migrate({n: SAMPLE[n] for n in sd.BLOCKS}, sd.SCHEMA.version_of(SAMPLE))


def page(name, html):
    p = W / (name + ".html")
    p.write_bytes(html.encode("utf-8"))
    return p


def build(p):
    r = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "build_overview.py"), str(p)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def refused(name, html, say):
    p = page(name, html)
    before = p.read_bytes()
    rc, out = build(p)
    assert rc == 1 and "ERROR" in out and say in out, (name, rc, out)
    assert p.read_bytes() == before and sorted(x.name for x in W.iterdir() if x.name.startswith("tmp")) == [], name


# ---- second run: unchanged
p = page("sample", sd.write_blocks(TEMPLATE, SAMPLE))
rc, out = build(p)
assert rc == 0 and "unchanged" not in out, out
first = p.read_bytes()
rc, out = build(p)
assert rc == 0 and "unchanged" in out and p.read_bytes() == first, out

# ---- the key figures are those of the sample data
html = first.decode("utf-8")
cards = html[html.index("<!-- AUTO:KPIS:START -->"):html.index("<!-- AUTO:KPIS:END -->")]
numbers = [int(n) for n in re.findall(r'<div class="card"><b>(\d+)</b>', cards)]
there = [r for r in SAMPLE["plugins"] if r["status"] != "removed"]
gone = [r for r in SAMPLE["plugins"] if r["status"] == "removed"]
open_candidates = [r for r in SAMPLE["candidates"] if not r.get("removal_reason")]
undiscussed = [r for r in there + [m for m in SAMPLE["mcp"] if m["status"] != "removed"] + open_candidates if not r.get("discussed")]
skills_on = [r for r in SAMPLE["claudeai-skills"] if r["status"] == "active"]
connected = [r for r in SAMPLE["mcp"] if r["status"] == "connected"]
want = [len(x) for x in (there, skills_on, connected, open_candidates, gone, undiscussed)]
assert numbers == want and min(want) > 0, (numbers, want)

# ---- HTML in data fields is shown as text
evil = '<img src=x onerror="alert(1)">&'
data = json.loads(json.dumps(SAMPLE))
data["plugins"][0].update(name="n" + evil, recommendation="r" + evil, purpose="p" + evil, usage="u" + evil, origin="o" + evil)
data["mcp"][0].update(security="s" + evil)
data["candidates"][0].update(note="c" + evil)
data["open-items"] = ["i" + evil]
data["tokens"]["note"] = "t" + evil
data["overlaps"]["fields"][0]["topic"] = "f" + evil
data["history"][-1]["note"] = "h" + evil
p = page("evil", sd.write_blocks(TEMPLATE, data))
rc, out = build(p)
assert rc == 0, out
html = p.read_bytes().decode("utf-8")
shown = html[:html.index('<script type="application/json"')]
assert "<img" not in shown
for mark in "nrpuosciftth":
    assert mark + "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&amp;" in shown, "field %r is not on the page as text" % mark

# ---- errors leave the file unchanged
good = sd.write_blocks(TEMPLATE, SAMPLE)
refused("json", sd.pattern("mcp").sub(lambda m: m.group(1) + "[{]" + m.group(3), good), "#data-mcp is not valid JSON")
bad = json.loads(json.dumps(SAMPLE))
bad["plugins"][2]["colour"] = "red"
refused("key", sd.write_blocks(TEMPLATE, bad), "unknown key 'colour'")
refused("marker", good.replace("<!-- AUTO:KPIS:START -->", ""), "KPIS")
refused("block", good.replace('id="data-plugins"', 'id="data-plugin"'), "#data-plugins not found")

print("test_build_overview: OK")
