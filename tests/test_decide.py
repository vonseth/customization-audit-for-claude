"""Tests for tools/decide.py. Run: python3 -I tests/test_decide.py
Works in temporary folders outside the project (always with --page); the real page is never touched."""
import concurrent.futures
import datetime
import itertools
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
sys.path.insert(0, str(ROOT / "tools"))
import setup_data as sud  # noqa: E402

SD = sud.load_modules(ROOT / "tools")
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()
TODAY = datetime.date.today().isoformat()


def member(name, role):
    return {"name": name, "tokens": 10, "role": role, "uniqueness": 3}


DATA = dict(SD.EMPTY, **{
    "meta": {"as_of": "2026-01-01", "schema_version": SD.SCHEMA.CURRENT},
    "plugins": [
        {"name": "alpha", "source": "local", "status": "installed", "recommendation": "old"},
        {"name": "beta tool@market", "source": "own-marketplace", "status": "disabled"},
        {"name": "twin", "source": "local", "status": "installed"},
        {"name": "twin", "source": "desktop", "status": "installed", "organization": "aaaa1111"},
        {"name": "twin", "source": "desktop", "status": "installed", "organization": "bbbb2222"},
        {"name": "pair", "source": "local", "status": "installed"},
        {"name": "pair", "source": "own-skill", "status": "installed"},
        {"name": "old", "source": "local", "status": "removed", "recommendation": "gone"},
        {"name": "core", "source": "local", "status": "installed"},
        {"name": "solo", "source": "own-skill", "status": "installed"}],
    "claudeai-skills": [{"name": "pdf", "status": "active"}],
    "mcp": [{"name": "X (a)", "kind": "connector", "status": "connected"},
            {"name": "X (b)", "kind": "connector", "status": "connected"}],
    "candidates": [{"name": "maybe", "kind": "plugin", "url": "https://example.org/maybe"},
                   {"name": "rejected", "kind": "plugin", "url": "https://example.org/no", "removal_reason": "no"}],
    "overlaps": {"measured_on": None, "fields": [
        {"topic": "Topic one", "members": [member("core", "core"), member("alpha", "complement")]},
        {"topic": "Topic two", "members": [member("solo", "core")]},
        {"topic": "Topic three", "members": [member("twin", "core"), member("pdf", "complement")]}]}})
TEMPLATE = SD.write_blocks(sud.rd(ROOT / sud.PAGE), DATA)
CASES = itertools.count(1)


def folder(notes=None, report=None, html=TEMPLATE):
    d = W / ("case %d" % next(CASES))
    d.mkdir()
    (d / sud.PAGE).write_bytes(html.encode("utf-8"))
    if notes is not None:
        (d / "notes.md").write_bytes(notes.encode("utf-8"))
    if report is not None:
        (d / "reports").mkdir()
        (d / "reports" / "audit-report.md").write_bytes(report.encode("utf-8"))
    return d


def run(d, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "decide.py")] + list(args)
                       + ["--page", str(d / sud.PAGE)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


def snap(d):
    return {p.relative_to(d).as_posix(): p.read_bytes() if p.is_file() else None for p in d.rglob("*")}


def data(d):
    return SD.read_blocks(sud.rd(d / sud.PAGE))


def row(d, block, name, **more):
    hit = [r for r in data(d)[block] if r["name"] == name and all(r.get(k) == v for k, v in more.items())]
    assert len(hit) == 1, (block, name, more, hit)
    return hit[0]


def text(d, name):
    return (d / name).read_bytes().decode("utf-8")


def ok(d, *args):
    rc, out = run(d, *args)
    assert rc == 0, (args, out)
    return out


def refused(d, *args, say):
    before = snap(d)
    rc, out = run(d, *args)
    assert rc == 1 and "Nothing was changed" in out, (args, rc, out)
    assert all(s in out for s in ([say] if isinstance(say, str) else say)), (args, out)
    assert snap(d) == before, (args, "files changed")


def only_changed(d, block, name, **more):
    """Every other row and every other block is as before."""
    now = data(d)
    for b in SD.BLOCKS:
        if b == "meta":
            continue
        if b != block:
            assert now[b] == DATA[b], b
        else:
            def rest(rows):
                return [r for r in rows if not (r["name"] == name and all(r.get(k) == v for k, v in more.items()))]
            assert rest(now[b]) == rest(DATA[b])


# ---------------------------------------------------------------- 1 the row on the page

def test_plugins():
    d = folder()
    ok(d, "alpha", "keep", "--reason", "Used daily", "--reason-de", "Täglich genutzt")
    r = row(d, "plugins", "alpha")
    assert (r["discussed"], r["status"], r["recommendation"]) == (
        True, "installed", {"en": "Used daily", "de": "Täglich genutzt"}), r
    only_changed(d, "plugins", "alpha")
    assert data(d)["meta"]["as_of"] == TODAY
    assert "Used daily" in text(d, "notes.md") and "Täglich" not in text(d, "notes.md") + text(d, "reports/audit-report.md")

    d = folder()
    out = ok(d, "alpha", "disable", "--reason", "Rarely used")
    r = row(d, "plugins", "alpha")
    assert (r["discussed"], r["status"], r["recommendation"]) == (True, "disabled", "Rarely used") and "Reminder" in out
    only_changed(d, "plugins", "alpha")

    d = folder()
    out = ok(d, "beta tool@market", "keep", "--reason", "Later")  # keep leaves the status
    assert row(d, "plugins", "beta tool@market")["status"] == "disabled" and "Reminder" not in out

    d = folder()
    ok(d, "BETA_tool", "keep", "--reason", "Found by a part of the name")
    assert row(d, "plugins", "beta tool@market")["discussed"] is True


def test_other_blocks():
    d = folder()
    ok(d, "X (a)", "remove", "--reason", "No longer needed")
    r = row(d, "mcp", "X (a)")
    assert (r["status"], r["discussed"], r["recommendation"]) == ("removed", True, "No longer needed")
    only_changed(d, "mcp", "X (a)")
    refused(d, "X (b)", "disable", "--reason", "x", say="only possible for plugins")

    d = folder()
    ok(d, "pdf", "keep", "--reason", "Needed")
    r = row(d, "claudeai-skills", "pdf")
    assert (r["status"], r["assessment"], r["discussed"]) == ("active", "Needed", True)
    refused(d, "pdf", "disable", "--reason", "x", say="only possible for plugins")
    ok(d, "pdf", "remove", "--reason", "Not used")
    r = row(d, "claudeai-skills", "pdf")
    assert (r["status"], r["assessment"], r["discussed"]) == ("removed", "Not used", True)
    assert [m["name"] for m in data(d)["overlaps"]["fields"][2]["members"]] == ["twin"]

    d = folder()
    ok(d, "maybe", "keep", "--reason", "Interesting")
    r = row(d, "candidates", "maybe")
    assert (r["discussed"], r["note"]) == (True, "Interesting") and "removal_reason" not in r
    assert "| maybe | Keep: Interesting | %s |" % TODAY in text(d, "notes.md")
    refused(d, "maybe", "disable", "--reason", "x", say="only possible for plugins")
    ok(d, "maybe", "remove", "--reason", "Too large")
    assert row(d, "candidates", "maybe")["removal_reason"] == "Too large"
    assert "maybe" not in text(d, "notes.md") and "| | | |" in text(d, "notes.md")


def test_search():
    d = folder()
    refused(d, "nothing", "keep", "--reason", "x", say="no open entry")
    refused(d, "old", "keep", "--reason", "x", say="no open entry")
    refused(d, "rejected", "keep", "--reason", "x", say="no open entry")
    refused(d, "X", "keep", "--reason", "x", say=["matches 2", "X (a)", "X (b)"])
    refused(d, "twin", "keep", "--reason", "x", say=["matches 3", "--source local", '--organization "aaaa1111"'])
    refused(d, "twin", "keep", "--reason", "x", "--block", "mcp", say="no open entry")
    refused(d, "alpha", "keep", "--reason", "x", "--block", "mcp", "--source", "local", say="block plugins only")
    ok(d, "twin", "keep", "--reason", "x", "--organization", "aaaa")
    assert row(d, "plugins", "twin", organization="aaaa1111")["discussed"] is True
    only_changed(d, "plugins", "twin", organization="aaaa1111")
    ok(d, "twin", "keep", "--reason", "y", "--organization", "")
    assert [r.get("discussed") for r in data(d)["plugins"] if r["name"] == "twin"] == [True, True, None]
    ok(d, "pair", "keep", "--reason", "z", "--source", "own-skill")
    assert row(d, "plugins", "pair", source="own-skill")["discussed"] is True


def test_exact_entry():
    """A name that is written out never changes another entry (found by the review of 1.8.0)."""
    d = folder()
    ok(d, "X (a)", "remove", "--reason", "z")
    refused(d, "X (a)", "remove", "--reason", "z", say="already recorded as removed")
    refused(d, "old", "remove", "--reason", "z", say="already recorded as removed")
    plugins = [{"name": "docs@one", "source": "local", "status": "installed"},
               {"name": "docs@two", "source": "local", "status": "removed"},
               {"name": "bare", "source": "local", "status": "installed"},
               {"name": "org", "source": "desktop", "status": "installed", "organization": "Org"},
               {"name": "org", "source": "desktop", "status": "installed", "organization": "Org Two"}]
    d = folder(html=SD.write_blocks(TEMPLATE, dict(SD.EMPTY, plugins=plugins)))
    refused(d, "docs@two", "remove", "--reason", "z", say="already recorded as removed")
    refused(d, "docs@three", "remove", "--reason", "z", say="no open entry")
    ok(d, "docs", "keep", "--reason", "z")             # a part of the name
    ok(d, "bare@market", "keep", "--reason", "z")      # the page holds only a part
    assert [r.get("discussed") for r in data(d)["plugins"][:3]] == [True, None, True]
    ok(d, "org", "keep", "--reason", "z", "--organization", "Org")
    ok(d, "org", "keep", "--reason", "z", "--organization", "Org Two")
    refused(d, "org", "keep", "--reason", "z", "--organization", "Or", say="matches 2")
    # the label of an entry changed since the row was written: a hint instead of silence
    plugins = [{"name": "a", "source": s, "status": "installed"} for s in ("local", "own-skill")]
    d = folder(html=SD.write_blocks(TEMPLATE, dict(SD.EMPTY, plugins=plugins)), notes=text(d, "notes.md").replace(
        "| bare |", "| a [plugins] |"))
    assert "does not clearly say" in ok(d, "a", "remove", "--source", "local", "--reason", "z") and "a [plugins] |" in text(d, "notes.md")
    # characters that only look like line ends stay as they are
    d = folder(report="# R\n\nold\u2028text\x0cmore\n\n## Changes made\n\n- x\n")
    refused(d, "alpha", "keep", "--reason", "one\u2028two", say="one line")
    ok(d, "alpha", "keep", "--reason", "fine")
    assert "old\u2028text\x0cmore\n" in text(d, "reports/audit-report.md")
    for block, value in (("meta", None), ("meta", []), ("overlaps", None), ("overlaps", {"fields": [{"topic": "t"}]})):
        d = folder(html=SD.pattern(block).sub(lambda m: m.group(1) + json.dumps(value) + m.group(3), TEMPLATE))
        rc, out = run(d, "alpha", "remove", "--reason", "x")
        assert rc == 1 and "Traceback" not in out and "ERROR" in out, (block, value, out)


def test_refusals():
    d = folder()
    refused(d, "alpha", "keep", "--reason", "two\nlines", say="one line")
    refused(d, "alpha", "keep", "--reason", " ", say="one line")
    refused(d, "alpha", "remove", "--reason", "x" * 91, say="91 characters")
    refused(d, "alpha", "remove", "--reason", "x", "--reason-de", "y" * 91, say="91 characters")
    refused(d, "core", "remove", "--reason", "x", say=["core of the overlap topic", "Topic one"])
    ok(d, "alpha", "remove", "--reason", "x" * 90)
    rc, _out = run(d, "alpha", "update", "--reason", "x")
    assert rc == 2
    with open(ROOT / "examples" / "sample-data.json", encoding="utf-8") as f:
        sample = json.load(f)
    s = folder(html=SD.write_blocks(TEMPLATE, SD.SCHEMA.migrate({n: sample[n] for n in SD.BLOCKS}, SD.SCHEMA.version_of(sample))))
    refused(s, "team-snippets", "keep", "--reason", "x", say="sample data")


def test_topics():
    d = folder()
    ok(d, "alpha", "remove", "--reason", "x")          # member leaves its topic
    fields = data(d)["overlaps"]["fields"]
    assert [m["name"] for m in fields[0]["members"]] == ["core"] and len(fields) == 3
    ok(d, "core", "remove", "--reason", "x")           # now the only member: the topic goes
    ok(d, "solo", "remove", "--reason", "x")
    assert [f["topic"] for f in data(d)["overlaps"]["fields"]] == ["Topic three"]
    # the core has namesakes that stay: no refusal, topic unchanged
    ok(d, "twin", "remove", "--reason", "x", "--source", "local")
    assert data(d)["overlaps"]["fields"] == DATA["overlaps"]["fields"][2:]
    ok(d, "twin", "remove", "--reason", "x", "--organization", "aaaa1111")
    refused(d, "twin", "remove", "--reason", "x", say="Topic three")  # the last one is the core
    d = folder()
    ok(d, "core", "disable", "--reason", "x")          # disabled stays a member
    assert data(d)["overlaps"] == DATA["overlaps"]


# ---------------------------------------------------------------- 2 report and decision table

def test_report():
    two = ("# Report\n\n## 1 First audit\n\n### Changes made\n\n- old line\n\n## 2 Second audit\n\n### 4a changes made\n\n"
           "```\n## Changes made\n```\n- newer line\n\n### Open\n\nText\n")
    d = folder(report=two)
    ok(d, "alpha", "keep", "--reason", "Why | not")
    line = "- %s: alpha: keep. Why | not\n" % TODAY
    assert text(d, "reports/audit-report.md") == two.replace("- newer line\n", "- newer line\n" + line)
    ok(d, "alpha", "remove", "--reason", "Done")
    assert text(d, "reports/audit-report.md") == two.replace(
        "- newer line\n", "- newer line\n" + line + "- %s: alpha: remove. Done\n" % TODAY)

    d = folder(report="# Bericht\r\n\r\nText")          # section missing, CRLF, no newline at the end
    ok(d, "alpha", "keep", "--reason", "R")
    assert text(d, "reports/audit-report.md") == (
        "# Bericht\r\n\r\nText\r\n\r\n## Changes made\r\n\r\n- %s: alpha: keep. R\r\n" % TODAY)

    d = folder(report="## Changes made\n\n## Next\n")    # empty section
    ok(d, "alpha", "keep", "--reason", "R")
    assert text(d, "reports/audit-report.md") == "## Changes made\n\n- %s: alpha: keep. R\n\n## Next\n" % TODAY

    d = folder()                                        # file missing
    ok(d, "alpha", "keep", "--reason", "R")
    assert text(d, "reports/audit-report.md") == "# Audit report\n\n## Changes made\n\n- %s: alpha: keep. R\n" % TODAY


def test_table():
    empty = sud.notes_text({})
    d = folder(notes=empty)
    ok(d, "alpha", "keep", "--reason", "a | b")
    want = empty.replace("| | | |\n", "| alpha | Keep: a \\| b | %s |\n" % TODAY)
    assert text(d, "notes.md") == want
    ok(d, "alpha", "keep", "--reason", "again")         # replaced, not added
    assert text(d, "notes.md") == empty.replace("| | | |\n", "| alpha | Keep: again | %s |\n" % TODAY)
    ok(d, "alpha", "remove", "--reason", "gone")        # first kept, then removed
    assert text(d, "notes.md") == empty

    mine = empty.replace("| | | |\n", "| Alpha | mine | 2025-01-01 |\n| other | stays | 2025-01-01 |\n")
    d = folder(notes=mine)
    ok(d, "alpha", "disable", "--reason", "x")
    assert text(d, "notes.md") == mine.replace("| Alpha | mine | 2025-01-01 |\n", "")
    before = text(d, "notes.md")
    ok(d, "solo", "remove", "--reason", "x")            # nothing to delete: file unchanged
    assert text(d, "notes.md") == before

    # names used more than once: block, organization and, if still needed, the source
    d = folder(notes=empty.replace("| | | |\n", "| twin | general | 2025-01-01 |\n"))
    out = ok(d, "twin", "keep", "--reason", "x", "--organization", "aaaa1111")
    assert "left unchanged" in out
    t = text(d, "notes.md")
    assert "| twin | general | 2025-01-01 |\n| twin [plugins, aaaa1111] | Keep: x | %s |\n" % TODAY in t, t
    out = ok(d, "twin", "remove", "--reason", "x", "--organization", "aaaa1111")
    assert "left unchanged" in out and "| twin | general |" in text(d, "notes.md") and "aaaa1111" not in text(d, "notes.md")
    ok(d, "pair", "keep", "--reason", "x", "--source", "local")
    ok(d, "pair", "keep", "--reason", "y", "--source", "own-skill")
    t = text(d, "notes.md")
    assert "| pair [plugins, local] | Keep: x |" in t and "| pair [plugins, own-skill] | Keep: y |" in t, t

    d = folder(notes="# Mine\n\nText\n")                 # table missing
    ok(d, "alpha", "remove", "--reason", "x")
    assert text(d, "notes.md") == "# Mine\n\nText\n"
    ok(d, "solo", "keep", "--reason", "x")
    t = text(d, "notes.md")
    assert t.startswith("# Mine\n\nText\n\n## Decisions (kept deliberately)\n") and "| solo | Keep: x | %s |\n" % TODAY in t

    d = folder(notes="## Decisions (kept deliberately)\n\nNo table.\n\n## Status and open items\n\nS\n")
    ok(d, "alpha", "keep", "--reason", "x")
    assert text(d, "notes.md") == (
        "## Decisions (kept deliberately)\n\nNo table.\n\n| Customization | Decision | Date |\n|---|---|---|\n"
        "| alpha | Keep: x | %s |\n\n## Status and open items\n\nS\n" % TODAY)

    # older copy: the table is in CLAUDE.md, the markers stay
    d = folder()
    rules = "# Rules\n\n" + "\n".join("<!-- USER:START %s -->\n%s<!-- USER:END %s -->\n" % (n, sud.NOTES_SECTIONS[n], n)
                                     for n in sud.USER_SECTIONS)
    (d / "CLAUDE.md").write_bytes(rules.encode("utf-8"))
    ok(d, "alpha", "keep", "--reason", "x")
    before, after = rules.splitlines(), text(d, "CLAUDE.md").splitlines()
    assert "| alpha | Keep: x | %s |" % TODAY in after and not (d / "notes.md").exists()
    assert [x for x in before if x not in after] in ([], ["| | | |"])
    assert set(sud.extract_user_sections(text(d, "CLAUDE.md"))[1].values()) == {"markers"}


# ---------------------------------------------------------------- 3 all or nothing

def test_restore():
    broken = TEMPLATE.replace("<!-- AUTO:KPIS:START -->", "")
    assert broken != TEMPLATE
    refused(folder(html=broken), "alpha", "keep", "--reason", "x", say="reports a problem")
    refused(folder(html=broken, notes="n\n", report="r\n"), "alpha", "keep", "--reason", "x", say="reports a problem")
    # building works, the check fails (relative link that must not be on the page)
    bad = TEMPLATE.replace('href="reports/"', 'href="nowhere/x.md"', 1)
    assert bad != TEMPLATE
    refused(folder(html=bad, notes=sud.notes_text({})), "alpha", "keep", "--reason", "x", say="check_overview.py")
    d = folder(notes="n\n")
    if os.name == "posix":
        real = d / "real.md"
        (d / "notes.md").rename(real)
        (d / "notes.md").symlink_to(real)
        refused(d, "alpha", "keep", "--reason", "x", say="symbolic link")


tests = [test_plugins, test_other_blocks, test_search, test_exact_entry, test_refusals, test_topics, test_report, test_table, test_restore]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for res in [pool.submit(t) for t in tests]:  # every test has its own folders
        res.result()
print("test_decide: OK")
