#!/usr/bin/env python3
"""Creates or refreshes the data folder of the plugin, and takes over the data of an older project copy.

Usage:
    python3 -I tools/setup_data.py
    python3 -I tools/setup_data.py --from <old project folder>
    python3 -I tools/setup_data.py --where

The data folder is ~/.claude/customization-audit/. It holds your overview page (audit-overview.html), your
decisions and status (notes.md) and your reports (reports/). It is separate from the plugin, so it survives
updates and an uninstall. CUSTOMIZATION_AUDIT_HOME replaces the home directory (for tests).

without options  Creates what is missing. If the page exists, its data blocks are put into the page template of
                 this version (migrated to the current data format), built and checked in a temporary folder and
                 compared with your page. Same: nothing is written. Different: your page is backed up with
                 tools/backup.py (reason before-setup) and replaced. Only the data blocks of the page are
                 yours; anything else you change in it is replaced here.
--from FOLDER    Takes over the data blocks of the page, the two sections "Decisions (kept deliberately)" and
                 "Status and open items" of CLAUDE.md and the files in reports/ from an older copy of this
                 project (any version). The old folder is only read. Refused if the data folder already holds
                 data of yours: real data on the page, a changed notes.md or files in reports/. Sample data is
                 replaced. reports/README.md comes from this version and does not count as a report.
--where          Prints the path of the data folder and writes nothing.

If anything fails, a data block of a page is missing or damaged, or the data comes from a newer version than these
tools, a message is printed and your data stays unchanged. Exit codes: 0 ok, 1 refused or failed, 2 usage error. No network. Standard library only, Python 3.9+.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # leave no __pycache__ folders behind in the plugin or in an updated copy
HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import backup  # noqa: E402
import paths  # noqa: E402

ROOT = HERE.parent
PAGE = "audit-overview.html"
NOTES = "notes.md"
RULES = "CLAUDE.md"
REPORTS = "reports"
REPORTS_README = "README.md"
NOISE = {"__pycache__", ".DS_Store"}
LATER_BLOCKS = {"history"}  # not in pages of every version; every other block must be there
USER_SECTIONS = {"decisions": "## Decisions (kept deliberately)", "status": "## Status and open items"}
MARK_RE = r"<!-- USER:START (%s) -->\r?\n(.*?)<!-- USER:END \1 -->(?:\r?\n)?"
NOTES_HEAD = """# Notes of your customization audit

Your decisions and the status of your audit. This file belongs to you; updates of the plugin never change it.
"""
NOTES_SECTIONS = {
    "decisions": """## Decisions (kept deliberately)

Only present these again if something changed (new version, new finding, different usage).

| Customization | Decision | Date |
|---|---|---|
| | | |
""",
    "status": """## Status and open items

Status: not started.

Open:
-
"""}


class Stop(Exception):
    """A refusal or failure with a message for the user (exit 1)."""


# ---------------------------------------------------------------- shared with tools/update.py

def extract_user_sections(text):
    """name -> raw text between the markers; old copies: found by heading. Returns (sections, how)."""
    found, how = {}, {}
    for name in USER_SECTIONS:
        m = re.search(MARK_RE % re.escape(name), text, re.S)
        if m:
            found[name], how[name] = m.group(2), "markers"
            continue
        head = USER_SECTIONS[name]
        m = re.search(r"^%s[ \t]*\r?\n.*?(?=^## |\Z)" % re.escape(head), text, re.S | re.M)
        if m:
            eol = "\r\n" if "\r\n" in m.group(0) else "\n"
            found[name], how[name] = m.group(0).rstrip("\r\n") + eol + eol, "heading"
    return found, how


def load_modules(tools_dir):
    """sample_data.py (block helpers) and its schema module of the given tools folder."""
    spec = importlib.util.spec_from_file_location("sample_data_upd", str(Path(tools_dir) / "sample_data.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_blocks_lenient(sd, html):
    """Data blocks of a page; a missing block (older version) is empty, broken JSON is an error."""
    out = {}
    for name in sd.BLOCKS:
        m = sd.pattern(name).search(html)
        if not m:
            out[name] = sd.EMPTY[name]
            continue
        try:
            out[name] = json.loads(m.group(2))
        except ValueError as e:
            raise Stop("data block #data-%s of the page is not valid JSON: %s" % (name, e))
    return out


def migrated(sd, blocks):
    try:
        return sd.SCHEMA.migrate(blocks, sd.SCHEMA.version_of(blocks))
    except ValueError as e:
        raise Stop(str(e))


def strip_version(blocks):
    b = dict(blocks)
    if isinstance(b.get("meta"), dict):
        b["meta"] = {k: v for k, v in b["meta"].items() if k != "schema_version"}
    return b


# ---------------------------------------------------------------- files

def rd(path):
    """Text of a file with its line endings untouched."""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_file(path, data):
    """Writes bytes through a temporary file next to the target, so a reader never sees half a file.
    An existing file keeps its permissions, a new one is readable only by its owner."""
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o600
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def report_files(folder):
    """relative path -> path of the reports below folder (without its own README.md); links are an error."""
    out = {}
    for cur, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in NOISE)
        for n in dirs + files:
            if (Path(cur) / n).is_symlink():
                raise Stop("%s is a symbolic link; replace it with the real file or folder first" % (Path(cur) / n))
        for n in sorted(files):
            rel = (Path(cur) / n).relative_to(folder).as_posix()
            if n not in NOISE and rel != REPORTS_README:
                out[rel] = Path(cur) / n
    return out


def notes_text(sections):
    parts = [sections.get(n, NOTES_SECTIONS[n]).replace("\r\n", "\n").strip("\n") for n in USER_SECTIONS]
    return NOTES_HEAD + "\n" + "\n\n".join(parts) + "\n"


# ---------------------------------------------------------------- page

def read_blocks(sd, html, page):
    """Data blocks of a page of the user. A missing block is damage, not "no data", so it stops here."""
    missing = [n for n in sd.BLOCKS if n not in LATER_BLOCKS and not sd.pattern(n).search(html)]
    if missing:
        raise Stop("%s has no readable data block %s; repair it or restore a backup of the page first" % (
            page, ", ".join("#data-" + n for n in missing)))
    return read_blocks_lenient(sd, html)


def no_link(*files):
    for p in files:
        if p.is_symlink():
            raise Stop("%s is a symbolic link; replace it with the real file first" % p)


def run_tool(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + p.stderr).strip()


def render_page(sd, html, source=None):
    """The page template of this version with the data blocks of html (None: empty), built and checked in a
    temporary folder. Returns its bytes. A block whose content stays the same keeps its exact text."""
    template = rd(ROOT / PAGE)
    if html is None:
        page = sd.write_blocks(template, sd.EMPTY)
    else:
        old = read_blocks(sd, html, source)
        new = migrated(sd, old)
        page = sd.write_blocks(template, new)
        for name in sd.BLOCKS:
            m = sd.pattern(name).search(html)
            if m and new[name] == old[name]:
                page = sd.pattern(name).sub(lambda t: t.group(1) + m.group(2) + t.group(3), page, count=1)
    with tempfile.TemporaryDirectory(prefix="audit-setup-") as tmp:
        copy = Path(tmp) / PAGE
        copy.write_bytes(page.encode("utf-8"))
        (Path(tmp) / REPORTS).mkdir()  # the page links to it
        for script in ("build_overview.py", "check_overview.py"):
            rc, out = run_tool(script, copy)
            if rc != 0:
                raise Stop("%s reports a problem with the data of the page:\n%s" % (script, out))
        return copy.read_bytes()


# ---------------------------------------------------------------- the two ways

def back_up(page):
    try:
        return backup.create_backup("before-setup", [page])
    except (backup.Refused, OSError) as e:
        raise Stop("no backup could be made: %s" % e)


def setup(data):
    sd = load_modules(HERE)
    page = data / PAGE
    no_link(page, data / NOTES)
    old = page.read_bytes() if page.exists() else None
    new = render_page(sd, rd(page) if old is not None else None, page)  # may stop; nothing is written before this line
    done = []
    (data / REPORTS).mkdir(parents=True, exist_ok=True)
    if not (data / NOTES).exists():
        write_file(data / NOTES, notes_text({}).encode("utf-8"))
        done.append("%s created" % NOTES)
    if not (data / REPORTS / REPORTS_README).exists():
        write_file(data / REPORTS / REPORTS_README, (ROOT / REPORTS / REPORTS_README).read_bytes())
        done.append("%s/ created" % REPORTS)
    if old != new:  # last, so a failure above leaves the page as it was
        done.append("page created" if old is None else
                    "page brought to this version; backup of the previous one: %s" % back_up(page))
        write_file(page, new)
    print("Data folder: %s" % data)
    print("\n".join("  " + d for d in done) if done else "  up to date, nothing was changed")


def take_over(data, src):
    sd = load_modules(HERE)
    if not (src / PAGE).is_file():
        raise Stop("%s is not a copy of this project (%s is missing)" % (src, PAGE))
    if data.exists() and src.resolve() == data.resolve():
        raise Stop("the old project folder and the data folder are the same folder")
    page, notes, reports = data / PAGE, data / NOTES, data / REPORTS
    no_link(page, notes)
    if page.exists() and sd.has_real_data(read_blocks(sd, rd(page), page)):
        raise Stop("your page in %s already holds data of an audit" % data)
    if notes.exists() and notes.read_bytes() != notes_text({}).encode("utf-8"):
        raise Stop("%s already holds entries of yours" % notes)
    if report_files(reports):
        raise Stop("%s already holds reports" % reports)

    # read everything first, then write
    html = rd(src / PAGE)
    new_page = render_page(sd, html, src / PAGE)
    sections, _how = extract_user_sections(rd(src / RULES)) if (src / RULES).is_file() else ({}, {})
    files = {rel: p.read_bytes() for rel, p in report_files(src / REPORTS).items()}
    files_here = {REPORTS_README: (ROOT / REPORTS / REPORTS_README).read_bytes()}
    old_page = page.read_bytes() if page.exists() else None
    old_notes = notes.read_bytes() if notes.exists() else None
    saved = back_up(page) if old_page is not None and old_page != new_page else None
    written = []
    try:
        for rel, content in dict(files, **files_here).items():
            target = reports / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if rel in files:
                written.append(target)
            write_file(target, content)
        write_file(notes, notes_text(sections).encode("utf-8"))
        write_file(page, new_page)
    except BaseException as e:  # put the few files back, so a second try is not refused
        for t in written:
            if t.exists():
                t.unlink()
        for path, content in ((notes, old_notes), (page, old_page)):
            if content is not None:
                path.write_bytes(content)
            elif path.exists():
                path.unlink()
        raise Stop("writing to %s failed, the previous state was restored: %s" % (data, e))

    blocks = read_blocks_lenient(sd, html)
    print("Taken over from %s (that folder was only read):" % src)
    names = [n for n in sd.BLOCKS if n != "meta" and blocks[n] != sd.EMPTY[n]]
    print("  page data: %s" % (", ".join(names) or "none, the page was empty"))
    if sd.is_sample(blocks):
        print("  note: this is the fictional sample data, not an audit of yours")
    for n, head in USER_SECTIONS.items():
        print("  %s: %s" % (head.lstrip("# "), "taken over" if n in sections else "not found, empty template used"))
    print("  reports: %d file(s)" % len(files))
    print("  not taken over: any other text of yours in %s" % RULES)
    if saved:
        print("  backup of the previous page: %s" % saved)
    print("Data folder: %s\nThe old folder is no longer needed; delete it yourself when you have checked the result." % data)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = list(sys.argv[1:] if argv is None else argv)
    if any(a in ("-h", "--help") for a in args):
        print(__doc__)
        return 0
    data = paths.data_dir()
    if args == ["--where"]:
        print(data)
        return 0
    if args and not (len(args) == 2 and args[0] == "--from"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        if args:
            take_over(data, Path(args[1]).expanduser())
        else:
            setup(data)
        return 0
    except (Stop, OSError, UnicodeDecodeError) as e:
        print("ERROR: %s\nYour data in %s is unchanged." % (e, data), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
