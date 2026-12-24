#!/usr/bin/env python3
"""Creates or refreshes the data folder of the plugin, and takes over the data of an older project copy.

Usage:
    python3 -I tools/setup_data.py
    python3 -I tools/setup_data.py --from <old project folder>
    python3 -I tools/setup_data.py --where

The data folder is ~/.claude/customization-audit/. It holds your audit data (audit-data.json), the
overview page built from it (audit-overview.html), your decisions and status (notes.md) and your reports (reports/). It is separate from the plugin, so it survives
updates and an uninstall. CUSTOMIZATION_AUDIT_HOME replaces the home directory (for tests).

without options  Creates what is missing. The page is built from audit-data.json (migrated to the current data
                 format) with the page template of this version, checked in a temporary folder and compared with
                 yours. Same: nothing is written. Different: data file and page are backed up with
                 tools/backup.py (reason before-setup) and replaced; anything you change in the page is replaced
                 here. A page that still holds the data itself (version 2.0.0) is moved: its data goes to
                 audit-data.json, its data blocks become empty. If the page and audit-data.json hold different
                 data, nothing is changed and you decide which one counts. A missing or damaged page is built
                 again from audit-data.json.
--from FOLDER    Takes over the data blocks of the page, the two sections "Decisions (kept deliberately)" and
                 "Status and open items" of CLAUDE.md and the files in reports/ from an older copy of this
                 project (any version). The old folder is only read. Refused if the data folder already holds
                 data of yours: real data in audit-data.json or on the page, a changed notes.md or files in
                 reports/. Sample data is replaced. A folder with an audit-data.json is refused as FOLDER: it is
                 a data folder of the plugin, copy it as a whole instead. reports/README.md comes from this version and does not count as a report.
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

sys.dont_write_bytecode = True  # leave no __pycache__ folders behind in the plugin
HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import backup  # noqa: E402
import paths  # noqa: E402

ROOT = HERE.parent
PAGE = "audit-overview.html"
DATA = "audit-data.json"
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


# ---------------------------------------------------------------- reading older copies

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


def content(blocks):
    """The data without the version stamp and without empty keys of meta (for comparing)."""
    b = strip_version(blocks)
    if isinstance(b.get("meta"), dict):
        b["meta"] = {k: v for k, v in b["meta"].items() if v is not None}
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


def read_data_file(sd, path):
    try:
        return sd.read_data_file(str(path))
    except ValueError as e:
        raise Stop(str(e))


def read_data(sd, page):
    """The data of a page, from the place that counts (see tools/sample_data.py)."""
    if sd.has_data_file(str(page)):
        return read_data_file(sd, Path(sd.data_path(str(page))))
    return read_blocks(sd, rd(page), page)


def no_link(*files):
    for p in files:
        if p.is_symlink():
            raise Stop("%s is a symbolic link; replace it with the real file first" % p)


def run_tool(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(HERE / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + p.stderr).strip()


def render_page(sd, values):
    """The page template of this version for these data, built and checked in a temporary folder. Returns its
    bytes; its data blocks are empty, the data belongs into audit-data.json."""
    with tempfile.TemporaryDirectory(prefix="audit-setup-") as tmp:
        copy = Path(tmp) / PAGE
        copy.write_bytes(sd.write_blocks(rd(ROOT / PAGE), sd.EMPTY).encode("utf-8"))
        (Path(tmp) / DATA).write_bytes(sd.data_text(values).encode("utf-8"))
        (Path(tmp) / REPORTS).mkdir()  # the page links to it
        for script in ("build_overview.py", "check_overview.py"):
            rc, out = run_tool(script, copy)
            if rc != 0:
                raise Stop("%s reports a problem with the data of the page:\n%s" % (script, out))
        return copy.read_bytes()


# ---------------------------------------------------------------- the two ways

def back_up(files):
    try:
        return backup.create_backup("before-setup", files)
    except (backup.Refused, OSError) as e:
        raise Stop("no backup could be made: %s" % e)


def has_filled_block(sd, page):
    """True if a damaged page still has a data block that is not empty (unreadable ones count)."""
    html = page.read_bytes().decode("utf-8", "replace")
    for name in sd.BLOCKS[1:]:  # without meta
        m = sd.pattern(name).search(html)
        try:
            if m and json.loads(m.group(2)) != sd.EMPTY[name]:
                return True
        except ValueError:
            return True
    return False


def choose_data(sd, page, data_file):
    """(the data that counts, migrated; a note for the user or None). Stops if the page and the data file hold
    different data."""
    if not data_file.exists():
        return (migrated(sd, read_blocks(sd, rd(page), page)) if page.exists() else sd.EMPTY), None
    in_file = migrated(sd, read_data_file(sd, data_file))
    empty = content(sd.EMPTY)
    if not page.exists():
        return in_file, None
    try:
        in_page = read_blocks(sd, rd(page), page)
    except (Stop, UnicodeDecodeError) as e:  # a damaged page is only a result of the data file and is built again
        if not has_filled_block(sd, page):
            return in_file, None
        if content(in_file) == empty:
            raise Stop("%s is empty, and the page that still holds data is damaged: %s" % (data_file, e))
        return in_file, ("the page was damaged and still had data blocks of its own; they were not taken over, "
                         "the page is in the backup")
    in_page = migrated(sd, in_page)
    if content(in_page) in (empty, content(in_file)):
        return in_file, None
    if content(in_file) == empty:
        return in_page, None
    raise Stop("%s and the data blocks in %s hold different data. Decide which one counts and rename the other file: "
               "without %s the data of the page counts, without %s that of the data file. Then run this again"
               % (data_file, page, DATA, PAGE))


def setup(data):
    sd = load_modules(HERE)
    page, data_file = data / PAGE, data / DATA
    no_link(page, data_file, data / NOTES)
    old = page.read_bytes() if page.exists() else None
    old_data = data_file.read_bytes() if data_file.exists() else None
    values, hint = choose_data(sd, page, data_file)
    new = render_page(sd, values)  # may stop; nothing is written before this line
    # an unchanged data file keeps its exact text
    new_data = old_data if old_data is not None and read_data_file(sd, data_file) == values else sd.data_text(values).encode("utf-8")
    done = []
    (data / REPORTS).mkdir(parents=True, exist_ok=True)
    if not (data / NOTES).exists():
        write_file(data / NOTES, notes_text({}).encode("utf-8"))
        done.append("%s created" % NOTES)
    if not (data / REPORTS / REPORTS_README).exists():
        write_file(data / REPORTS / REPORTS_README, (ROOT / REPORTS / REPORTS_README).read_bytes())
        done.append("%s/ created" % REPORTS)
    # last, so a failure above leaves data and page as they were. First the data, then the page: if the second step
    # fails, both hold the same data and the next run finishes the move.
    changed = [p for p, before, after in ((data_file, old_data, new_data), (page, old, new)) if before not in (None, after)]
    if changed:
        done.append("backup of the previous state: %s" % back_up([p for p in (data_file, page) if p.exists()]))
    if old_data != new_data:
        done.append("%s %s" % (DATA, "brought to the current data format" if old_data is not None else
                               "created" if old is None else "created with the data of the page"))
        write_file(data_file, new_data)
    if old != new:
        done.append("page created" if old is None else "page brought to this version")
        write_file(page, new)
    if hint:
        done.append("note: " + hint)
    print("Data folder: %s" % data)
    print("\n".join("  " + d for d in done) if done else "  up to date, nothing was changed")


def take_over(data, src):
    sd = load_modules(HERE)
    if not (src / PAGE).is_file():
        raise Stop("%s is not a copy of this project (%s is missing)" % (src, PAGE))
    if data.exists() and src.resolve() == data.resolve():
        raise Stop("the old project folder and the data folder are the same folder")
    own = DATA if (src / DATA).exists() or (src / DATA).is_symlink() else NOTES
    if own == DATA or ((src / NOTES).exists() and not (src / RULES).exists()):  # notes.md alone: data folder of 2.0.0
        raise Stop("%s holds the file %s, so it is a data folder of the plugin and not an older copy of the project. Copy the "
                   "whole folder to %s instead" % (src, own, data))
    page, data_file, notes, reports = data / PAGE, data / DATA, data / NOTES, data / REPORTS
    no_link(page, data_file, notes)
    if data_file.exists() and sd.has_real_data(read_data_file(sd, data_file)):
        raise Stop("%s already holds data of an audit" % data_file)
    if page.exists() and sd.has_real_data(read_blocks(sd, rd(page), page)):
        raise Stop("your page in %s already holds data of an audit" % data)
    if notes.exists() and notes.read_bytes() != notes_text({}).encode("utf-8"):
        raise Stop("%s already holds entries of yours" % notes)
    if report_files(reports):
        raise Stop("%s already holds reports" % reports)

    # read everything first, then write
    blocks = read_blocks(sd, rd(src / PAGE), src / PAGE)
    values = migrated(sd, blocks)
    new_page, new_data = render_page(sd, values), sd.data_text(values).encode("utf-8")
    sections, _how = extract_user_sections(rd(src / RULES)) if (src / RULES).is_file() else ({}, {})
    files = {rel: p.read_bytes() for rel, p in report_files(src / REPORTS).items()}
    files_here = {REPORTS_README: (ROOT / REPORTS / REPORTS_README).read_bytes()}
    old_page = page.read_bytes() if page.exists() else None
    old_data = data_file.read_bytes() if data_file.exists() else None
    old_notes = notes.read_bytes() if notes.exists() else None
    changed = old_page not in (None, new_page) or old_data not in (None, new_data)
    saved = back_up([p for p in (data_file, page) if p.exists()]) if changed else None
    written = []
    try:
        for rel, content in dict(files, **files_here).items():
            target = reports / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if rel in files:
                written.append(target)
            write_file(target, content)
        write_file(notes, notes_text(sections).encode("utf-8"))
        write_file(data_file, new_data)
        write_file(page, new_page)
    except BaseException as e:  # put the few files back, so a second try is not refused
        for t in written:
            if t.exists():
                t.unlink()
        for path, content in ((notes, old_notes), (data_file, old_data), (page, old_page)):
            if content is not None:
                path.write_bytes(content)
            elif path.exists():
                path.unlink()
        raise Stop("writing to %s failed, the previous state was restored: %s" % (data, e))

    print("Taken over from %s (that folder was only read):" % src)
    names = [n for n in sd.BLOCKS if n != "meta" and blocks[n] != sd.EMPTY[n]]
    print("  audit data: %s" % (", ".join(names) or "none, the page was empty"))
    if sd.is_sample(blocks):
        print("  note: this is the fictional sample data, not an audit of yours")
    for n, head in USER_SECTIONS.items():
        print("  %s: %s" % (head.lstrip("# "), "taken over" if n in sections else "not found, empty template used"))
    print("  reports: %d file(s)" % len(files))
    print("  not taken over: any other text of yours in %s" % RULES)
    if saved:
        print("  backup of the previous data: %s" % saved)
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
