#!/usr/bin/env python3
"""Records one decision in all places at once: overview page, report and decision table.

Usage:
    python3 -I tools/decide.py <name> keep|remove|disable --reason TEXT [--reason-de TEXT]
                               [--block plugins|claudeai-skills|mcp|candidates] [--source SOURCE]
                               [--organization NAME] [--page PATH]

It changes the documentation only, never an installed customization: uninstall or disable first, check the
result, then record it here.

    keep       reviewed and deliberately kept (a candidate: worth keeping on the list)
    remove     is removed (a candidate: rejected)
    disable    is disabled (plugins and own skills only)

    --reason        the reason, one line; with remove at most 90 characters
    --reason-de     German text for the page; without it --reason is shown in both languages. The report and the
                    decision table always get --reason.
    --block, --source, --organization   narrow the search if a name exists more than once. --source
                    (own-marketplace, desktop, local, own-skill) applies to plugins only; --organization compares
                    the beginning, "" means the entry without an organization.
    --page          the overview page (default: ../audit-overview.html next to this script); reports/ and
                    notes.md are taken from its folder

The name is compared as a whole first. Then one name may be a part of the other ("docs" finds "docs@market" and the
other way round, but "docs@two" never finds "docs@one"). Entries already removed and rejected candidates do not
count. No match or several matches: a message, nothing is written.

What is written, all or nothing:
  1. the audit data (audit-data.json next to the page, else the data blocks in the page):
     the row of the entry (discussed, recommendation / assessment / note / removal_reason, status),
     with remove also the overlap topic it belongs to, and today's date as "As of"; then the page is built
     and checked. Token values stay as they are: measure them again after remove and disable.
  2. reports/audit-report.md: a line at the end of the last section "Changes made"
  3. the table "Decisions (kept deliberately)" in notes.md (in an older copy without notes.md: in CLAUDE.md):
     keep adds or replaces the row, remove and disable delete it
If building or checking fails, all files are put back.

Exit codes: 0 recorded, 1 refused or failed (nothing changed), 2 usage error. No network. Standard library only.
"""
import argparse
import datetime
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(HERE))
import diff_inventory as di  # noqa: E402
import setup_data as sud  # noqa: E402
from setup_data import Stop, rd  # noqa: E402

BLOCKS = ("plugins", "claudeai-skills", "mcp", "candidates")
SOURCES = ("own-marketplace", "desktop", "local", "own-skill")
MAX_REASON = 90  # limit of the column text, see check 11 of tools/check_overview.py
HEAD = sud.USER_SECTIONS["decisions"]
HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
CELL = re.compile(r"(?<!\\)\|")


# ---------------------------------------------------------------- find the entry

def gone(block, row):
    return bool(di.text_of(row.get("removal_reason")).strip()) if block == "candidates" else row.get("status") == "removed"


def same_org(row, org):
    have = str(row.get("organization") or "")
    if not org or not have:
        return org == have
    return have.startswith(org) or org.startswith(have)


def describe(block, row):
    parts = ["--block %s" % block]
    if block == "plugins":
        parts.append("--source %s" % row.get("source"))
    if block != "candidates":
        parts.append('--organization "%s"' % (row.get("organization") or ""))
    return "%s   (%s)" % (row.get("name"), " ".join(parts))


def find_row(blocks, a):
    if a.source is not None and a.block not in (None, "plugins"):
        raise Stop("--source applies to the block plugins only")
    wanted = (a.block,) if a.block else ("plugins",) if a.source is not None else BLOCKS
    every = [(b, r) for b in wanted for r in blocks[b]
             if (a.source is None or r.get("source") == a.source)
             and (a.organization is None or same_org(r, a.organization))]
    pool = [(b, r) for b, r in every if not gone(b, r)]
    asked = di.norm(a.name)
    hits = [(b, r) for b, r in pool if di.norm(r["name"]) == asked]
    if not hits and any(di.norm(r["name"]) == asked for _b, r in every):
        raise Stop("no open entry named %r on the page: it is already recorded as removed or rejected" % a.name)
    hits = hits or [(b, r) for b, r in pool if asked in di.keys(r["name"]) or di.norm(r["name"]) in di.keys(a.name)]
    if len(hits) > 1 and a.organization:  # "Org" is also the beginning of "Org Two": the exact name wins
        hits = [(b, r) for b, r in hits if r.get("organization") == a.organization] or hits
    if not hits:
        raise Stop("no open entry named %r on the page (entries already removed do not count)" % a.name)
    if len(hits) > 1:
        raise Stop("%r matches %d entries; use the full name or add the options in brackets:\n%s" % (
            a.name, len(hits), "\n".join("  - " + describe(b, r) for b, r in hits)))
    return hits[0]


def label_of(blocks, block, row):
    """Name used in the decision table; with block and organization if the page has the name more than once."""
    same = [(b, r) for b in BLOCKS for r in blocks[b] if di.norm(r["name"]) == di.norm(row["name"])]
    if len(same) == 1:
        return row["name"], False

    def extra(b, r):
        return ", ".join(x for x in (b, str(r.get("organization") or "")) if x)
    text = extra(block, row)
    if block == "plugins" and sum(1 for b, r in same if extra(b, r) == text) > 1:
        text += ", " + str(row.get("source"))
    return "%s [%s]" % (row["name"], text), True


# ---------------------------------------------------------------- the three texts

def change_blocks(blocks, block, row, decision, reason):
    """Changes the row (and, with remove, the overlap topics) in place. Returns the names of the changed blocks."""
    if decision == "disable" and block != "plugins":
        raise Stop("disable is only possible for plugins and own skills, %r is in the block %s" % (row["name"], block))
    row["discussed"] = True
    if block == "candidates":
        row["removal_reason" if decision == "remove" else "note"] = reason
        return {block}
    if block == "claudeai-skills":
        row["assessment"] = reason
    else:
        row["recommendation"] = reason
    if decision == "keep":
        return {block}
    row["status"] = {"remove": "removed", "disable": "disabled"}[decision]
    if decision == "disable" or any(r["name"] == row["name"] and not gone(b, r)
                                    for b in BLOCKS[:3] for r in blocks[b]):
        return {block}
    fields = blocks["overlaps"].get("fields") or []
    keep = []
    for f in fields:
        rest = [m for m in f["members"] if m["name"] != row["name"]]
        if len(rest) == len(f["members"]):
            keep.append(f)
        elif rest:
            if not any(m["role"] == "core" for m in rest):
                raise Stop("%r is the core of the overlap topic %r, which has other members. Decide first which of them "
                           "becomes the core, change the topic in the audit data, then record this again"
                           % (row["name"], di.text_of(f["topic"])))
            keep.append(dict(f, members=rest))
    if keep == fields:
        return {block}
    blocks["overlaps"]["fields"] = keep
    return {block, "overlaps"}


def eol_of(text):
    return "\r\n" if "\r\n" in text else "\n"


def lines_of(text):
    """Like splitlines(), but only at real line ends (not at U+2028, form feed ... inside a text)."""
    out = re.split(r"\r?\n", text)
    return out[:-1] if not out[-1] else out


def headings(lines):
    """(line number, level, title) of every Markdown heading outside code fences."""
    out, fence = [], False
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
        m = None if fence else HEADING.match(ln)
        if m:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def section_end(lines, heads, start, level):
    """Line number after the last non-empty line of a section."""
    end = next((i for i, lv, _t in heads if i > start and lv <= level), len(lines))
    end = next((i for i in range(start + 1, end) if lines[i].startswith("<!-- USER:END")), end)
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    return end


def report_text(old, line):
    if old is None:
        return "# Audit report\n\n## Changes made\n\n%s\n" % line
    eol, lines = eol_of(old), lines_of(old)
    heads = headings(lines)
    found = [h for h in heads if "changes made" in h[2].lower()]
    if not found:
        return old.rstrip("\r\n") + eol * 2 + "## Changes made" + eol * 2 + line + eol
    start, level, _t = found[-1]
    end = section_end(lines, heads, start, level)
    new = [line] if lines[end - 1].lstrip().startswith(("- ", "* ")) else ["", line]
    if end < len(lines) and lines[end].strip():
        new.append("")
    return eol.join(lines[:end] + new + lines[end:]) + eol


def cells(ln):
    return [c.strip().replace("\\|", "|") for c in CELL.split(ln.strip().strip("|") if ln.strip() != "|" else "")]


def notes_text(old, label, known, name, row):
    """New text of the decision table (row None: only delete). Returns (text or None if unchanged, hint).
    known: the labels of all entries of this name (empty if there is only one)."""
    if old is None:
        if row is None:
            return None, ""
        old = sud.notes_text({})
    eol, lines = eol_of(old), lines_of(old)
    heads = headings(lines)
    start = next((i for i, _lv, t in heads if t == HEAD.lstrip("# ")), None)
    template = sud.NOTES_SECTIONS["decisions"].splitlines()
    if start is None:
        if row is None:
            return None, ""
        while lines and not lines[-1].strip():
            lines.pop()
        start = len(lines) + (1 if lines else 0)
        lines += ([""] if lines else []) + template
        heads = headings(lines)
    end = section_end(lines, heads, start, 2)
    head = next((i for i in range(start, end - 1) if lines[i].lstrip().startswith("|")
                 and re.fullmatch(r"[\s|:-]+", lines[i + 1]) and "-" in lines[i + 1]), None)
    if head is None:
        if row is None:
            return None, ""
        lines[end:end] = [""] + template[-3:]
        head, end = end + 1, end + 4
    first = head + 2
    last = first
    while last < len(lines) and lines[last].lstrip().startswith("|"):
        last += 1
    rows, hint, placed = [], "", False
    for ln in lines[first:last]:
        c = cells(ln)
        if not any(c):
            continue  # empty line of the template
        if di.norm(c[0]) == di.norm(label):
            if row is not None and not placed:
                rows.append(row)
                placed = True
            continue
        if known and di.norm(c[0]) not in known and (di.norm(c[0]) == di.norm(name)
                                                     or di.norm(c[0]).startswith(di.norm(name + " ["))):
            hint = ("the decision table has a row %r that does not clearly say which of the entries of this name it means; "
                    "it was left unchanged" % c[0])
        rows.append(ln)
    if row is not None and not placed:
        rows.append(row)
    if row is None and len([ln for ln in lines[first:last] if any(cells(ln))]) == len(rows):
        return None, hint
    lines[first:last] = rows or [template[-1]]
    return eol.join(lines) + eol, hint


# ---------------------------------------------------------------- write

def write_all(page, texts):
    """Writes the files, builds and checks the page; on any problem every file is put back."""
    before = {p: p.read_bytes() if p.exists() else None for p in texts}
    new_dirs = [p.parent for p in texts if not p.parent.exists()]
    try:
        for p, text in texts.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            sud.write_file(p, text.encode("utf-8"))
        for script in ("build_overview.py", "check_overview.py"):
            rc, out = sud.run_tool(script, page)
            if rc != 0:
                raise Stop("%s reports a problem:\n%s" % (script, out))
    except BaseException as e:
        for p, content in before.items():
            if content is not None:
                if p.read_bytes() != content:
                    sud.write_file(p, content)
            elif p.exists():
                p.unlink()
        for d in new_dirs:
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        if isinstance(e, (Stop, OSError, UnicodeError)):
            raise Stop("%s" % e)
        raise


def decide(a):
    page = Path(a.page).expanduser().absolute()
    folder = page.parent
    report = folder / "reports" / "audit-report.md"
    notes = folder / "notes.md"
    rules = folder / "CLAUDE.md"
    if not notes.exists() and rules.is_file() and HEAD in rd(rules).splitlines():
        notes = rules  # older copy: the table is still in CLAUDE.md
    sud.no_link(page, folder / sud.DATA, report, notes)

    for text in (a.reason, a.reason_de):
        if text is not None and (not text.strip() or text.splitlines() != [text]):
            raise Stop("the reason must be one line of text")
        if text is not None and a.decision == "remove" and len(text) > MAX_REASON:
            raise Stop("the reason has %d characters; with remove at most %d fit into the column" % (len(text), MAX_REASON))
    sd = sud.load_modules(HERE)
    blocks = sud.read_data(sd, page)
    if sd.is_sample(blocks):
        raise Stop("the page holds the fictional sample data; remove it and run an audit first")
    for b in BLOCKS:
        if not isinstance(blocks[b], list) or not all(isinstance(r, dict) and isinstance(r.get("name"), str) for r in blocks[b]):
            raise Stop("the data block %s is damaged; run tools/build_overview.py for details" % b)

    ov = blocks["overlaps"]
    if not isinstance(blocks["meta"], dict) or not isinstance(ov, dict) or not isinstance(ov.get("fields", []), list) or not all(
            isinstance(f, dict) and isinstance(f.get("members"), list) and "topic" in f
            and all(isinstance(m, dict) and "name" in m and "role" in m for m in f["members"]) for f in ov.get("fields", [])):
        raise Stop("the data block meta or overlaps is damaged; run tools/build_overview.py for details")

    block, row = find_row(blocks, a)
    label, ambiguous = label_of(blocks, block, row)
    reason = {"en": a.reason, "de": a.reason_de} if a.reason_de is not None else a.reason
    changed = change_blocks(blocks, block, row, a.decision, reason)
    today = datetime.date.today().isoformat()
    blocks["meta"]["as_of"] = today
    texts = {page: rd(page)}  # also if only the data file changes: the build changes the page, a failure restores it
    source, text = sd.changed_source(page, blocks)
    texts[Path(source)] = text
    texts[report] = report_text(rd(report) if report.exists() else None,
                                "- %s: %s: %s. %s" % (today, label, a.decision, a.reason))
    line = None
    if a.decision == "keep":
        line = "| %s |" % " | ".join(CELL.sub(r"\\|", x) for x in (label, "Keep: " + a.reason, today))
    known = {di.norm(label_of(blocks, b, r)[0]) for b in BLOCKS for r in blocks[b]
             if di.norm(r["name"]) == di.norm(row["name"])} if ambiguous else set()
    new_notes, hint = notes_text(rd(notes) if notes.exists() else None, label, known, row["name"], line)
    if new_notes is not None:
        texts[notes] = new_notes
    write_all(page, texts)

    print("Recorded: %s: %s" % (label, a.decision))
    print("  page:   %s (block %s%s, as of %s), built and checked" % (
        page, block, " and overlap topics" if "overlaps" in changed else "", today))
    print("  report: %s" % report)
    print("  table:  %s" % (notes if new_notes is not None else "no row to change"))
    if hint:
        print("  note: %s" % hint)
    if a.decision != "keep" and block != "candidates":
        print("  Reminder: the token values of the page are unchanged; measure them again. Only the documentation was "
              "changed, not the customization itself.")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = list(sys.argv[1:] if argv is None else argv)
    if any(x in ("-h", "--help") for x in args):
        print(__doc__)
        return 0
    ap = argparse.ArgumentParser(prog="decide.py", add_help=False, allow_abbrev=False)
    ap.add_argument("name")
    ap.add_argument("decision", choices=("keep", "remove", "disable"))
    ap.add_argument("--reason", required=True)
    ap.add_argument("--reason-de")
    ap.add_argument("--block", choices=BLOCKS)
    ap.add_argument("--source", choices=SOURCES)
    ap.add_argument("--organization")
    ap.add_argument("--page", default=str(HERE.parent / sud.PAGE))
    a = ap.parse_args(args)
    try:
        decide(a)
        return 0
    except (Stop, OSError, UnicodeError) as e:
        print("ERROR: %s\nNothing was changed." % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
