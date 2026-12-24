"""Tests for tools/setup_data.py. Run: python3 -I tests/test_setup_data.py
Every case has its own fake home (CUSTOMIZATION_AUDIT_HOME) in a temp dir; the real home is never touched."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()
sys.path.insert(0, str(ROOT / "tools"))
import setup_data as sud  # noqa: E402

SD = sud.load_modules(ROOT / "tools")
SAMPLE = json.loads((ROOT / "examples" / "sample-data.json").read_text(encoding="utf-8"))
REAL = dict(SAMPLE, meta={"as_of": "2026-03-01"})  # the sample entries as if they were a real audit (schema 0)
TEMPLATE = (ROOT / "audit-overview.html").read_text(encoding="utf-8")
count = 0


def home():
    global count
    count += 1
    h = W / ("home%d" % count)
    h.mkdir()
    return h, h / ".claude" / "customization-audit"


def run(h, *args):
    env = dict(os.environ, CUSTOMIZATION_AUDIT_HOME=str(h))
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "setup_data.py")] + [str(a) for a in args],
                       capture_output=True, text=True, env=env, cwd=str(W))
    assert "Traceback" not in p.stderr, p.stderr
    return p.returncode, p.stdout, p.stderr


def snap(folder):
    return {p.relative_to(folder).as_posix(): (p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
            for p in sorted(Path(folder).rglob("*"))}


def values(page):
    """The data of a data folder: in audit-data.json, while the blocks of the page are empty."""
    assert sud.read_blocks_lenient(SD, Path(page).read_text(encoding="utf-8")) == SD.EMPTY
    return sud.strip_version(SD.read_data_file(str(Path(page).parent / sud.DATA)))


def with_blocks(blocks):
    return SD.write_blocks(TEMPLATE, blocks)


def old_copy(name, page, rules=None, reports=()):
    d = W / name
    (d / "reports").mkdir(parents=True)
    (d / "audit-overview.html").write_text(page, encoding="utf-8")
    (d / "reports" / "README.md").write_text("old readme\n", encoding="utf-8")
    if rules is not None:
        (d / "CLAUDE.md").write_bytes(rules.encode("utf-8"))
    for rel, text in reports:
        (d / "reports" / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / "reports" / rel).write_text(text, encoding="utf-8")
    return d


RULES = ("# CLAUDE.md\nrules\n<!-- USER:START decisions -->\n## Decisions (kept deliberately)\n\n| mine | keep | 2026 |\n"
         "<!-- USER:END decisions -->\n\n<!-- USER:START status -->\n## Status and open items\n\nStatus: done Ä.\n"
         "<!-- USER:END status -->\n")
README = (ROOT / "reports" / "README.md").read_bytes()

# ---- --where and the command line: nothing is written
h, data = home()
assert run(h, "--where") == (0, str(data) + "\n", "") and snap(h) == {}
for bad in (["--from"], ["x"], ["--where", "x"], ["--from", "a", "b"]):
    assert run(h, *bad)[0] == 2 and snap(h) == {}, bad

# ---- no data folder: created; a second run changes nothing
rc, out, err = run(h)
assert rc == 0 and err == "", (out, err)
assert sorted(p.name for p in data.iterdir()) == ["audit-data.json", "audit-overview.html", "notes.md", "reports"]
assert os.name != "posix" or (data / sud.DATA).stat().st_mode & 0o777 == 0o600
assert (data / "reports" / "README.md").read_bytes() == README
assert values(data / "audit-overview.html") == sud.strip_version(SD.EMPTY)
notes = (data / "notes.md").read_text(encoding="utf-8")
assert all(notes.count(x) == 1 for x in sud.USER_SECTIONS.values()) and "USER:" not in notes
before = snap(h)
rc, out, err = run(h)
assert rc == 0 and "nothing was changed" in out and snap(h) == before, out

# ---- existing page of an older version (schema 0, hand formatted block, other fixed texts): replaced with a backup
h, data = home()
data.mkdir(parents=True)
pretty = json.dumps(REAL["plugins"], ensure_ascii=False, indent=1)
page = with_blocks(REAL).replace("<title>", "<title>OLD ")
page = SD.pattern("plugins").sub(lambda m: m.group(1) + pretty + m.group(3), page)
page = page.replace("<!-- AUTO:VERSION:START -->", "").replace("<!-- AUTO:VERSION:END -->", "")
(data / "audit-overview.html").write_text(page, encoding="utf-8")
(data / "notes.md").write_text("my notes\n", encoding="utf-8")
rc, out, err = run(h)
assert rc == 0 and "backup" in out, (out, err)
new = (data / "audit-overview.html").read_text(encoding="utf-8")
assert values(data / "audit-overview.html") == sud.strip_version(REAL) and "<title>OLD" not in new
assert json.loads((data / sud.DATA).read_text(encoding="utf-8"))["meta"]["schema_version"] == 2 and (data / "notes.md").read_text() == "my notes\n"
saved = list((h / ".claude" / "backups").rglob("*audit-overview.html"))
assert len(saved) == 1 and saved[0].read_text(encoding="utf-8") == page
before = snap(h)
assert run(h)[0] == 0 and snap(h) == before

# ---- the data moves from the page (2.0.0) into audit-data.json
def folder(page=None, blocks=None):
    """A data folder with this page text and these blocks in audit-data.json."""
    h, data = home()
    data.mkdir(parents=True)
    if page is not None:
        (data / "audit-overview.html").write_text(page, encoding="utf-8")
    if blocks is not None:
        (data / sud.DATA).write_text(json.dumps(blocks), encoding="utf-8")
    return h, data, data / "audit-overview.html", data / sud.DATA


def stored(h):
    """name -> text of the files in the backups below a fake home."""
    return {f.name: f.read_text(encoding="utf-8") for f in (h / ".claude" / "backups").rglob("*")
            if f.is_file() and f.name != "manifest.json"}


NOW = SD.SCHEMA.migrate(REAL, 0)
OTHER = dict(NOW, plugins=NOW["plugins"][:1])
h, data, page, dfile = folder(with_blocks(NOW))
rc, out, err = run(h)
assert rc == 0 and "created with the data of the page" in out and values(page) == sud.strip_version(REAL), (out, err)
assert any(with_blocks(NOW) == t for t in stored(h).values()) and "notes-sync" in page.read_text(encoding="utf-8")
moved, moved_page = dfile.read_bytes(), page.read_bytes()
before = snap(h)
assert run(h)[0] == 0 and snap(h) == before

# interrupted move (data in both places), also with an older format on the page: only the blocks are emptied
for html in (with_blocks(NOW), with_blocks(REAL)):
    h, data, page, dfile = folder(html)
    dfile.write_bytes(moved)
    rc, out, err = run(h)
    assert rc == 0 and dfile.read_bytes() == moved and page.read_bytes() == moved_page, (out, err)
    assert len(stored(h)) == 2, stored(h).keys()

# page missing or damaged: built again from the data file; without the data file a damaged page stays an error (below)
for html in (None, "", "<html>hello</html>", SD.pattern("mcp").sub(lambda m: m.group(1) + "[{" + m.group(3), with_blocks(OTHER))):
    h, data, page, dfile = folder(html)
    dfile.write_bytes(moved)
    rc, out, err = run(h)
    assert rc == 0 and dfile.read_bytes() == moved and page.read_bytes() == moved_page, (html, out, err)
    assert html is None or html in stored(h).values()
    assert ("were not taken over" in out) == (html is not None and "data-plugins" in html), out
# ... but an empty data file never replaces a damaged page that still has data
for blocks in (SD.EMPTY, NOW):
    h, data, page, dfile = folder(SD.pattern("mcp").sub(lambda m: m.group(1) + "[{" + m.group(3), with_blocks(OTHER)), blocks)
    before = snap(h)
    rc, out, err = run(h)
    assert rc == (1 if blocks is SD.EMPTY else 0), (out, err)
    assert rc == 0 or "damaged" in err and snap(h) == before, err

# different data: stop; one of the two is empty: the other one counts; sample data counts like other data
for html, blocks in ((with_blocks(OTHER), NOW), (with_blocks(SAMPLE), NOW), (with_blocks(OTHER), SAMPLE)):
    h, data, page, dfile = folder(html, blocks)
    before = snap(h)
    rc, out, err = run(h)
    assert rc == 1 and "different data" in err and "rename" in err and snap(h) == before, (out, err)
h, data, page, dfile = folder(with_blocks(NOW), {k: v for k, v in dict(SD.EMPTY, meta={}).items() if k != "history"})
assert run(h)[0] == 0 and values(page) == sud.strip_version(REAL)
h, data, page, dfile = folder(TEMPLATE, NOW)
assert run(h)[0] == 0 and values(page) == sud.strip_version(REAL)

# data file: older format is migrated with a backup, newer or damaged is refused
h, data, page, dfile = folder(None, REAL)
rc, out, err = run(h)
assert rc == 0 and json.loads(dfile.read_text(encoding="utf-8")) == NOW and json.dumps(REAL) in stored(h).values(), (out, err)
for text, needle in ((json.dumps(dict(REAL, meta={"schema_version": 99})), "newer version"), ("{", "cannot read"),
                     (json.dumps(dict(NOW, extra=[])), "unknown block"), ('{"meta": {}}', "missing block")):
    h, data, page, dfile = folder(TEMPLATE)
    dfile.write_text(text, encoding="utf-8")
    before = snap(h)
    rc, out, err = run(h)
    assert rc == 1 and needle in err and snap(h) == before, (needle, out, err)

# a link as data file is refused
h, data, page, dfile = folder(TEMPLATE)
(W / "elsewhere.json").write_bytes(moved)
dfile.symlink_to(W / "elsewhere.json")
src = old_copy("source", with_blocks(NOW), RULES)
for args in ([], ["--from", src]):
    rc, out, err = run(h, *args)
    assert rc == 1 and "symbolic link" in err and dfile.is_symlink() and (W / "elsewhere.json").read_bytes() == moved, err

# --from: refused for real data in the data file or on the page, each on its own, and for a data folder as source
for html, blocks in ((TEMPLATE, OTHER), (None, OTHER), (with_blocks(OTHER), SD.EMPTY), (with_blocks(OTHER), SAMPLE), (with_blocks(OTHER), None)):
    h, data, page, dfile = folder(html, blocks)
    before = snap(h)
    rc, out, err = run(h, "--from", src)
    assert rc == 1 and "already holds data" in err and snap(h) == before, (out, err)
h, data, page, dfile = folder(TEMPLATE, SAMPLE)                      # sample data is replaced, with a backup
assert run(h, "--from", src)[0] == 0 and values(page) == sud.strip_version(REAL) and json.dumps(SAMPLE) in stored(h).values()
h2, _ = home()
rc, out, err = run(h2, "--from", data)
assert rc == 1 and "is a data folder of the plugin" in err and snap(h2) == {}, err
_, data, page, dfile = folder(with_blocks(NOW))                      # a data folder of 2.0.0: notes.md, no audit-data.json
(data / "notes.md").write_text("my notes\n", encoding="utf-8")
rc, out, err = run(h2, "--from", data)
assert rc == 1 and "is a data folder of the plugin" in err and snap(h2) == {}, err

# ---- errors: newer data format, broken JSON, data that breaks a rule: exit 1, nothing changed
long = json.loads(json.dumps(REAL))
next(r for r in long["plugins"] if r["status"] == "installed")["purpose"] = "x" * 91
for what, html, text in (
        ("newer", with_blocks(dict(REAL, meta={"as_of": None, "schema_version": 99})), "newer version"),
        ("broken", SD.pattern("mcp").sub(lambda m: m.group(1) + "[{" + m.group(3), with_blocks(REAL)), "not valid JSON"),
        ("rule", with_blocks(long), "limit 90")):
    h, data = home()
    data.mkdir(parents=True)
    (data / "audit-overview.html").write_text(html, encoding="utf-8")
    before = snap(h)
    rc, out, err = run(h)
    assert rc == 1 and text in err and snap(h) == before, (what, out, err)
    # the same page in an old copy: refused as well, and no data folder appears
    src = old_copy("bad-" + what, html)
    h2, data2 = home()
    rc, out, err = run(h2, "--from", src)
    assert rc == 1 and text in err and snap(h2) == {}, (what, err)

# ---- --from: page, sections and reports; the old folder stays byte for byte the same
src = old_copy("old", with_blocks(REAL), RULES, [("audit-report.md", "report\n"), ("sub/part.md", "part\n"), ("inventory.tsv", "t\n")])
before_src = snap(src)
h, data = home()
rc, out, err = run(h, "--from", src)
assert rc == 0 and err == "", (out, err)
assert snap(src) == before_src
assert values(data / "audit-overview.html") == sud.strip_version(REAL)
notes = (data / "notes.md").read_text(encoding="utf-8")
assert "| mine | keep | 2026 |" in notes and "Status: done Ä." in notes and "rules" not in notes and "USER:" not in notes
assert (data / "reports" / "sub" / "part.md").read_text() == "part\n" and (data / "reports" / "inventory.tsv").exists()
assert (data / "reports" / "README.md").read_bytes() == README
before = snap(h)
assert run(h)[0] == 0 and snap(h) == before                       # a normal run right after it changes nothing
rc, out, err = run(h, "--from", src)                               # a second takeover is refused
assert rc == 1 and "already holds" in err and snap(h) == before

# ---- --from an older version: no history block, no markers (found by heading), Windows line endings
no_hist = re.sub(r'<script type="application/json" id="data-history">.*?</script>\r?\n?', "", with_blocks(REAL), flags=re.S)
assert "data-history" not in no_hist.split("<!-- Data blocks")[1]
plain = re.sub(r"<!-- USER:.*? -->\n", "", RULES).replace("\n", "\r\n")
src = old_copy("old13", no_hist, plain)
h, data = home()
rc, out, err = run(h, "--from", src)
assert rc == 0, (out, err)
assert values(data / "audit-overview.html") == dict(sud.strip_version(REAL), history=[])
notes = (data / "notes.md").read_bytes().decode("utf-8")
assert "| mine | keep | 2026 |" in notes and "Status: done Ä." in notes and "\r" not in notes
# ... and without CLAUDE.md: the template is used and named
h, data = home()
src = old_copy("norules", with_blocks(REAL))
rc, out, err = run(h, "--from", src)
assert rc == 0 and "not found" in out and (data / "notes.md").read_text(encoding="utf-8") == sud.notes_text({})

# ---- --from into an existing data folder
src = W / "old"
h, data = home()
assert run(h)[0] == 0
(data / "audit-overview.html").write_text(with_blocks(SAMPLE), encoding="utf-8")   # sample data may be replaced
rc, out, err = run(h, "--from", src)
assert rc == 0 and "backup of the previous data" in out and values(data / "audit-overview.html") == sud.strip_version(REAL)
for what, change in (("page", lambda d: (d / "audit-overview.html").write_text(with_blocks(REAL), encoding="utf-8")),
                     ("notes", lambda d: (d / "notes.md").write_text(sud.notes_text({}) + "mine\n", encoding="utf-8")),
                     ("report", lambda d: (d / "reports" / "x.md").write_text("mine\n", encoding="utf-8"))):
    h, data = home()
    assert run(h)[0] == 0
    change(data)
    before = snap(h)
    rc, out, err = run(h, "--from", src)
    assert rc == 1 and "already holds" in err and snap(h) == before, (what, out, err)

# ---- --from: not a copy, the data folder itself, a link in reports/
h, data = home()
assert run(h, "--from", W)[0] == 1 and run(h, "--from", W / "nowhere")[0] == 1 and snap(h) == {}
assert run(h)[0] == 0
before = snap(h)
rc, out, err = run(h, "--from", data)
assert rc == 1 and "same folder" in err and snap(h) == before
linked = old_copy("linked", with_blocks(REAL))
(linked / "reports" / "link.md").symlink_to(W / "old" / "CLAUDE.md")
rc, out, err = run(h, "--from", linked)
assert rc == 1 and "symbolic link" in err and snap(h) == before

# ---- a write that fails half-way puts the previous state back
os.environ["CUSTOMIZATION_AUDIT_HOME"] = str(h)
real_write = sud.write_file


def failing(path, content):
    if path.name == "audit-overview.html":
        raise OSError("disk full")
    real_write(path, content)


sud.write_file = failing
try:
    sud.take_over(data, W / "old")
    raise AssertionError("no error")
except sud.Stop as e:
    assert "disk full" in str(e)
sud.write_file = real_write
assert SD.read_data_file(str(data / sud.DATA)) == SD.EMPTY and not sud.report_files(data / "reports") and (data / "notes.md").read_text(encoding="utf-8") == sud.notes_text({})
assert values(data / "audit-overview.html") == sud.strip_version(SD.EMPTY)
assert run(h, "--from", W / "old")[0] == 0

# ---- a missing or damaged block is an error, never "no data": in the data folder, in the old copy, in a foreign page
damaged = with_blocks(REAL).replace('id="data-mcp"', "id='data-mcp'")
for what, html in (("damaged", damaged), ("empty", ""), ("foreign", "<html>hello</html>")):
    h, data = home()
    data.mkdir(parents=True)
    (data / "audit-overview.html").write_text(html, encoding="utf-8")
    before = snap(h)
    src = W / ("dmg " + what)
    src.mkdir()
    (src / "audit-overview.html").write_text(html, encoding="utf-8")
    for args in ([], ["--from", W / "old"]):
        rc, out, err = run(h, *args)
        assert rc == 1 and "no readable data block" in err and snap(h) == before, (what, args, out, err)
    h2, _ = home()
    rc, out, err = run(h2, "--from", src)
    assert rc == 1 and "no readable data block" in err and snap(h2) == {}, (what, out, err)

# ---- relative path with spaces, CRLF page, permissions
src = old_copy("old copy with spaces", with_blocks(REAL).replace("\n", "\r\n"), RULES)
h, data = home()
rc, out, err = run(h, "--from", "old copy with spaces/")            # run() starts in W
assert rc == 0 and values(data / "audit-overview.html") == sud.strip_version(REAL), (out, err)
before = snap(h)
assert run(h)[0] == 0 and snap(h) == before
page = data / "audit-overview.html"
if os.name == "posix":
    assert page.stat().st_mode & 0o777 == 0o600
    page.chmod(0o640)
page.write_text(page.read_text(encoding="utf-8") + "<!-- mine -->\n", encoding="utf-8")
if os.name == "posix" and os.geteuid() != 0:                        # a write that fails leaves the page as it was
    (data / "reports" / "README.md").unlink()
    (data / "reports").chmod(0o555)
    before = page.read_bytes()
    rc, out, err = run(h)
    assert rc == 1 and page.read_bytes() == before and "is unchanged" in err, (out, err)
    (data / "reports").chmod(0o755)
assert run(h)[0] == 0 and "<!-- mine -->" not in page.read_text(encoding="utf-8")
assert os.name != "posix" or page.stat().st_mode & 0o777 == 0o640

# ---- a page that is a link is refused
real = W / "real.html"
page.replace(real)
page.symlink_to(real)
before = real.read_bytes()
rc, out, err = run(h)
assert rc == 1 and "symbolic link" in err and page.is_symlink() and real.read_bytes() == before

# ---- data format (schema_version): old data is stamped, newer or invalid data is refused, a page keeps the number
SCH = SD.SCHEMA
assert SAMPLE["meta"]["schema_version"] == SCH.CURRENT and SCH.version_of({"meta": {"as_of": None}}) == 0
assert SCH.migrate({"meta": {"as_of": None}}, 0)["meta"]["schema_version"] == 2
for bad, text in ((SCH.CURRENT + 1, "newer version"), (-1, "invalid schema_version"), (True, "invalid schema_version"),
                  ("1", "invalid schema_version"), (1.5, "invalid schema_version")):
    try:
        sud.migrated(SD, {"meta": {"schema_version": bad}})
        raise AssertionError("accepted: %r" % (bad,))
    except sud.Stop as e:
        assert text in str(e), (bad, e)

copy = W / "schema"
shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".DS_Store", ".update-state.json"))
page = copy / "audit-overview.html"


def tool(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(copy / "tools" / script)] + [str(a) for a in args],
                       capture_output=True, text=True, cwd=str(copy))
    return p.returncode, p.stdout + p.stderr


(copy / "none.json").write_text("{}", encoding="utf-8")
assert tool("import_data.py", "none.json", "--replace")[0] == 0     # empty, whatever the real page holds
text = page.read_text(encoding="utf-8")
assert '"schema_version": 2' in text
page.write_text(text.replace('"schema_version": 2', '"schema_version": 99'), encoding="utf-8")
rc, out = tool("build_overview.py")
assert rc == 1 and "newer than these tools" in out, out
page.write_text(text.replace(', "schema_version": 2', ""), encoding="utf-8")      # data without a version
assert tool("build_overview.py")[0] == 0 and tool("check_overview.py")[0] == 0
(copy / "old.json").write_text(json.dumps(dict(SAMPLE, meta={"as_of": "2026-01-15", "sample": True})), encoding="utf-8")
assert tool("import_data.py", "old.json", "--replace")[0] == 0
assert '"schema_version": 2' in page.read_text(encoding="utf-8"), "import must migrate to the current format"
assert tool("import_data.py", "--export", "new.json")[0] == 0
assert json.loads((copy / "new.json").read_text(encoding="utf-8"))["meta"]["schema_version"] == 2
assert tool("sample_data.py", "remove")[0] == 0                      # a page with only the version stamp is "empty"
assert tool("sample_data.py", "load")[0] == 0 and tool("sample_data.py", "remove")[0] == 0

# ---- sections of an old CLAUDE.md with Windows line endings: one by its markers, one by its heading
crlf = ("# T\r\n<!-- USER:START decisions -->\r\nmine\r\nline2\r\n<!-- USER:END decisions -->\r\nrest\r\n"
        "## Status and open items\r\nmy status\r\n\r\n## Next\r\n")
sections, how = sud.extract_user_sections(crlf)
assert how == {"decisions": "markers", "status": "heading"} and sections["decisions"] == "mine\r\nline2\r\n", (sections, how)
assert sections["status"] == "## Status and open items\r\nmy status\r\n\r\n", sections

print("test_setup_data: OK")
