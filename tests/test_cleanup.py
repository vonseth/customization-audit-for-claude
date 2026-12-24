"""Tests for the section "Clean-up candidates" and data format 2. Run: python3 -I tests/test_cleanup.py
Works on pages in a temporary folder; the real page is only read."""
import concurrent.futures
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


sd, bo = load("sample_data"), load("build_overview")
TEMPLATE = (ROOT / "audit-overview.html").read_bytes().decode("utf-8")
SAMPLE = json.loads((ROOT / "examples" / "sample-data.json").read_text(encoding="utf-8"))
PERIOD = {"from": "2026-01-02", "to": "2026-03-04"}


def tool(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


def page(name, plugins=(), skills=(), mcp=(), period=PERIOD, **more):
    """Builds a page with this data; returns (path, section text)."""
    meta = {"as_of": "2026-03-05", "schema_version": sd.SCHEMA.CURRENT}
    if period:
        meta["usage_period"] = period
    d = W / name
    d.mkdir()
    p = d / "audit-overview.html"
    data = dict(sd.EMPTY, meta=meta, plugins=list(plugins), mcp=list(mcp), **more)
    data["claudeai-skills"] = list(skills)
    p.write_bytes(sd.write_blocks(TEMPLATE, data).encode("utf-8"))
    rc, out = tool("build_overview.py", p)
    assert rc == 0, (name, out)
    rc, out = tool("check_overview.py", p)
    assert rc == 0 and "PASS 16" in out, (name, out)
    return p, part(p)


def part(p):
    html = p.read_bytes().decode("utf-8")
    return html[html.index("<!-- AUTO:CLEANUP:START -->"):html.index("<!-- AUTO:CLEANUP:END -->")]


def plug(name, tokens, calls=None, **more):
    r = dict({"name": name, "source": "local", "status": "installed", "tokens": tokens}, **more)
    if calls is not None:
        r["usage_count"] = calls
    return r


def skill(name, tokens, calls=None, **more):
    r = dict({"name": name, "status": "active", "tokens": tokens}, **more)
    if calls is not None:
        r["usage_count"] = calls
    return r


def names(text):
    return re.findall(r'<span class="cu-name">([^<]*?)(?: <span|</span>)', text)


def case_order():
    _p, t = page("order", [
        plug("one-call", "~100", 1), plug("many-calls", "~4,000", 1000), plug("unused-small", "~90", 0),
        plug("unused-big", "~1,550", 0), plug("used-expensive", 1550, 4), plug("zero-tokens", "0", 0),
        plug("discussed", "~9,000", 0, discussed=True), plug("off", "~9,000", 0, status="disabled"),
        plug("gone", "~9,000", 0, status="removed"), plug("no-digit", "–", 0), plug("no-count", "~9,000")],
        [skill("web", "~120", 0), skill("web-done", "~800", 0, discussed=True), skill("web-gone", "~800", 0, status="removed")],
        [{"name": "server", "kind": "connector", "status": "connected", "tokens": "~5,000", "usage_count": 0}])
    assert names(t) == ["unused-big", "web", "unused-small", "zero-tokens", "used-expensive", "one-call", "many-calls"], names(t)
    for text in ("no calls counted, 1,550 tokens per session", "keine Aufrufe gezählt, 1.550 Tokens je Sitzung",
                 "4 calls, 1,550 tokens per session", "4 Aufrufe, 1.550 Tokens je Sitzung", "1 call, 100 tokens",
                 "1 Aufruf, 100 Tokens", "1,000 calls", "1.000 Aufrufe", "is missing: 2.", "fehlt: 2.",
                 "Counted from 2 January 2026 to 4 March 2026. ", "Gezählt vom 2. Januar 2026 bis 4. März 2026. ",
                 "in the mobile app are not counted", "Handy-App werden nicht gezählt", "MCP servers are missing",
                 "MCP-Server fehlen"):
        assert text in t, (text, t)


def case_numbers():
    for text, n in (("~1,550", 1550), ("1.550 (estimated)", 1550), ("~1'550", 1550), ("~1 550", 1550), ("1\u202f234\u00a0567", 1234567),
                    ("0", 0), ("~95", 95), ("1550", 1550), ("120, 3 skills", 120), ("55 mostly", 55), ("~1.5k", None), ("2 k", None),
                    ("12.5", None), ("0,5", None), ("–", None), ("", None)):
        assert bo.first_number(bo.Text(text)) == n, (text, bo.first_number(bo.Text(text)))
    _p, t = page("numbers", [plug("k", "~1.5k", 0), plug("ok", "~1 550", 0, recommendation="see section 12 — Foo")])
    assert names(t) == ["ok"] and "is missing: 1." in t


def case_limit():
    _p, t = page("limit", [plug("p%02d" % i, i, 0) for i in range(1, 13)])
    assert names(t) == ["p%02d" % i for i in range(12, 2, -1)], names(t)


def case_same_name():
    _p, t = page("same", [plug("twin", 50, 0, organization="Org A", source="desktop"), plug("twin", 40, 0), plug("solo", 30, 0),
                          plug("Twin", 20, 0, source="own-skill"), plug("mine", 9, 0, source="own-marketplace")],
                 [skill("twin", 10, 0), skill("mine", 5, 0, discussed=True)])
    for en, de in (("desktop plugin, Org A", "Desktop-Plugin, Org A"), ("local plugin", "lokales Plugin"),
                   ("own skill", "eigener Skill"), ("claude.ai skill", "claude.ai-Skill"),
                   ("plugin from an own marketplace", "Plugin aus eigenem Marktplatz")):
        assert '<span class="cu-src">(%s)</span>' % bo.bi(en, de) in t, (en, t)
    assert '<span class="cu-name">solo</span>' in t


def case_empty_texts():
    p = W / "blank.html"
    p.write_bytes(sd.write_blocks(TEMPLATE, sd.EMPTY).encode("utf-8"))
    assert tool("build_overview.py", p)[0] == 0
    assert "No audit yet." in part(p) and "Noch kein Audit." in part(p)
    # nothing undiscussed comes before "not counted"
    _p, t = page("decided", [plug("a", 5, discussed=True), plug("b", 5, status="disabled")], period=None)
    assert "Nothing left to decide" in t and "Nichts mehr zu entscheiden" in t and "<li>" not in t
    _p, t = page("uncounted", [plug("a", 5)], period=None)
    assert "Usage not counted yet." in t and "Nutzung noch nicht gezählt." in t and "missing" not in t
    # counted, but nothing can be rated: only the line with the number
    _p, t = page("unrated", [plug("a", 5), plug("b", "–", 3)])
    assert "is missing: 2." in t and "<li>" not in t and "Counted from" not in t and "No " not in t, t
    # counts without a period: list without the sentence on the period
    _p, t = page("no-period", [plug("a", 5, 1)], period=None)
    assert names(t) == ["a"] and "Counted from" not in t and "Gezählt vom" not in t and "MCP servers are missing" in t


def case_check_finds():
    p, _t = page("check", [plug("a", 50, 0), plug("b", 40, 0), plug("c", 30)])
    html = p.read_bytes().decode("utf-8")
    li = re.findall(r"  <li>.*?</li>\n", part(p))
    assert len(li) == 2
    for what, bad in (("swapped", html.replace(li[0] + li[1], li[1] + li[0])), ("number", html.replace("counted, 50", "counted, 51")),
                      ("unrated", html.replace("is missing: 1.", "is missing: 2.").replace("fehlt: 1.", "fehlt: 2.")),
                      ("old number", html.replace("section 06 — Doc", "section 05 — Doc")),
                      ("gap", html.replace(">04 — ", ">14 — "))):
        assert bad != html, what
        q = W / "check" / (what.replace(" ", "-") + ".html")
        q.write_bytes(bad.encode("utf-8"))
        rc, out = tool("check_overview.py", q)
        assert rc == 1 and "FAIL 16" in out, (what, out)


def case_snapshot():
    p, _t = page("snap", [plug("a", "–", 3), plug("b", "0", 0, organization="Org"), plug("c", "~1,550 (estimated)", status="disabled"),
                          plug("d", 9, 9, status="removed")], [skill("s", {"en": "~7", "de": "~7"})],
                 [{"name": "m", "kind": "connector", "status": "connected", "tokens": "~5", "context_tokens": 77, "usage_count": 2},
                  {"name": "n", "kind": "connector", "status": "not_signed_in", "tokens": "~5"}],
                 tokens={"now": 100}, history=[{"date": "2026-01-01", "tokens": 5, "installed": 1, "removed": 0, "candidates": 0}])
    rc, out = tool("history.py", "snapshot", "--date", "2026-03-05", p)
    assert rc == 0, out
    old, new = bo.read_block(p.read_text(encoding="utf-8"), "history")
    assert "items" not in old  # snapshots from before 1.7.0 stay as they are
    assert new["usage_period"] == PERIOD and new["items"] == [
        {"name": "a", "block": "plugins", "source": "local", "status": "installed", "usage_count": 3, "tokens": None},
        {"name": "b", "block": "plugins", "source": "local", "organization": "Org", "status": "installed", "usage_count": 0, "tokens": 0},
        {"name": "c", "block": "plugins", "source": "local", "status": "disabled", "usage_count": None, "tokens": 1550},
        {"name": "s", "block": "claudeai-skills", "status": "active", "usage_count": None, "tokens": 7},
        {"name": "m", "block": "mcp", "status": "connected", "usage_count": 2, "tokens": 77},
        {"name": "n", "block": "mcp", "status": "not_signed_in", "usage_count": None, "tokens": None}], new["items"]
    assert tool("check_overview.py", p)[0] == 0


def case_format_1():
    """An export in format 1 can be read; the new keys are refused with a clear message if they are wrong."""
    one = json.loads(json.dumps(SAMPLE))
    one["meta"] = {"as_of": "2026-01-15", "schema_version": 1}
    for b in ("plugins", "claudeai-skills", "mcp"):
        for r in one[b]:
            r.pop("usage_count", None)
    for h in one["history"]:
        h.pop("items", None)
        h.pop("usage_period", None)
    (W / "one.json").write_text(json.dumps(one), encoding="utf-8")
    p = W / "one.html"
    p.write_bytes(sd.write_blocks(TEMPLATE, sd.EMPTY).encode("utf-8"))
    rc, out = tool("import_data.py", W / "one.json", p)
    assert rc == 0 and "Usage not counted yet." in part(p), out
    assert bo.read_block(p.read_text(encoding="utf-8"), "meta")["schema_version"] == 2
    for what, say in ((dict(plugins=[plug("a", 5, -1)]), "usage_count"), (dict(plugins=[plug("a", 5, True)]), "usage_count"),
                      (dict(meta={"as_of": None, "usage_period": {"from": "2026-02-01", "to": "2026-01-01"}}), "usage_period"),
                      (dict(meta={"as_of": None, "usage_period": {"from": "2026-02-01"}}), "usage_period"),
                      (dict(history=[dict(one["history"][0], items=[{"name": "a", "block": "x", "status": "installed"}])]), "key block"),
                      (dict(history=[dict(one["history"][0], items=[{"name": "a", "block": "mcp", "status": "connected", "source": "local"}])]), "unknown key 'source'"),
                      (dict(history=[dict(one["history"][0], items=[{"block": "mcp", "status": "connected"}])]), "'name' is missing")):
        try:
            bo.load_all(sd.write_blocks(TEMPLATE, dict(sd.EMPTY, **what)))
        except bo.Fail as e:
            assert say in str(e), (say, e)
        else:
            raise AssertionError("accepted: %s" % what)


with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for job in [pool.submit(f) for k, f in sorted(globals().items()) if k.startswith("case_")]:
        job.result()
print("test_cleanup: OK")
