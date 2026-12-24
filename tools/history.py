#!/usr/bin/env python3
"""Keeps the history of your audits (the block "history" of the audit data).

Usage:  python3 -I tools/history.py snapshot [--date YYYY-MM-DD] [--note TEXT] [--replace] [path-to-html]
        python3 -I tools/history.py list [path-to-html]
        Default page: ../audit-overview.html (relative to this script). Its data is in audit-data.json next to it;
        only if that file does not exist, in the data blocks of the page.

snapshot  Appends the current numbers of the page as one snapshot and rebuilds the page:
            tokens      = data-tokens "now"
            installed   = plugins and own skills that are not removed (like the first key figure card)
            removed     = plugins and own skills with status removed (like the "removed" key figure card)
            candidates  = candidates still listed as not installed
            items       = tokens and usage_count of every entry that is not removed (for later comparisons;
                          for MCP servers the tokens are context_tokens; null = no number on the page)
            usage_period = data-meta "usage_period", if set
          --date defaults to today. A second snapshot with the same date is refused unless --replace is
          given (then the existing one is overwritten). A date before the latest snapshot is refused.
          Run it after the numbers of the page are final, e.g. at the end of an audit.
          With two or more snapshots the token card shows a "History" timeline.
list      Prints the snapshots as a table.

-h, --help (anywhere in the arguments) prints this help and exits 0.

If the build fails, the page is restored. Standard library only.
"""
import datetime
import importlib.util
import os
import re
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ folders behind
HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bo, sd = load("build_overview"), load("sample_data")


def history_of(blocks):
    if not isinstance(blocks["history"], list):
        raise SystemExit("ERROR: the data block history must be a list.")
    return blocks["history"]


def items(data):
    out = []
    for block in ("plugins", "claudeai-skills", "mcp"):
        for r in data[block]:
            if r["status"] == "removed":
                continue
            it = {"name": r["name"], "block": block}
            if block == "plugins":
                it["source"] = r["source"]
            if r["organization"]:
                it["organization"] = r["organization"]
            it.update(status=r["status"], usage_count=r["usage_count"],
                      tokens=r["context_tokens"] if block == "mcp" else bo.first_number(r["tokens"]))
            out.append(it)
    return out


def current_numbers(path):
    try:
        data = bo.load_all(sd.read_text(path), path)
    except bo.Fail as e:
        raise SystemExit("ERROR: %s" % e)
    if not data["tokens"]:
        raise SystemExit("ERROR: the page has no measured tokens (the data block tokens is empty). Nothing was changed.")
    pl = data["plugins"]
    snap = {"tokens": data["tokens"]["now"],
            "installed": sum(1 for r in pl if r["status"] != "removed"),
            "removed": sum(1 for r in pl if r["status"] == "removed"),
            "candidates": sum(1 for r in data["candidates"] if r["removal_reason"].empty()),
            "items": items(data)}
    if data["meta"]["usage_period"]:
        snap["usage_period"] = data["meta"]["usage_period"]
    return snap


def snapshot(path, date, note, replace):
    blocks = sd.load_blocks(path)
    hist = history_of(blocks)
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        print("ERROR: --date must look like YYYY-MM-DD.", file=sys.stderr)
        return 1
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        print("ERROR: %s is not a valid date." % date, file=sys.stderr)
        return 1
    dates = [h.get("date") for h in hist if isinstance(h, dict)]
    if date in dates and not replace:
        print("ERROR: a snapshot for %s already exists. Use --replace to overwrite it, or --date for another day. "
              "Nothing was changed." % date, file=sys.stderr)
        return 1
    rest = [h for h in hist if not (isinstance(h, dict) and h.get("date") == date)]
    if rest and date < max(h.get("date", "") for h in rest):
        print("ERROR: %s is before the latest snapshot (%s). Nothing was changed." % (date, max(h.get("date", "") for h in rest)), file=sys.stderr)
        return 1
    snap = {"date": date}
    snap.update(current_numbers(path))
    if note:
        snap["note"] = note
    new_hist = rest + [snap]
    rc, out = sd.save_blocks(path, dict(blocks, history=new_hist))
    if rc != 0:
        print("ERROR: the build failed; the page was restored.\n" + out, file=sys.stderr)
        return 1
    print("Snapshot %s: %d tokens, %d installed, %d removed, %d candidates (%d snapshot%s in total)"
          % (date, snap["tokens"], snap["installed"], snap["removed"], snap["candidates"], len(new_hist),
             "" if len(new_hist) == 1 else "s"))
    return 0


def listing(path):
    hist = history_of(sd.load_blocks(path))
    if not hist:
        print("No snapshots yet. Create one with: python3 -I tools/history.py snapshot")
        return 0
    print("%-12s %8s %10s %8s %11s  %s" % ("date", "tokens", "installed", "removed", "candidates", "note"))
    for h in hist:
        note = h.get("note", "")
        if isinstance(note, dict):
            note = note.get("en") or note.get("de") or ""
        print("%-12s %8s %10s %8s %11s  %s" % (h.get("date"), h.get("tokens"), h.get("installed"), h.get("removed"),
                                              h.get("candidates"), note))
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(errors="backslashreplace")
    args = sys.argv[1:]
    if any(a in ("-h", "--help") for a in args):
        print(__doc__)
        return 0
    if not args or args[0] not in ("snapshot", "list"):
        print(__doc__, file=sys.stderr)
        return 2
    cmd, rest = args[0], args[1:]
    date, note, replace, pos = datetime.date.today().isoformat(), "", False, []
    i = 0
    while i < len(rest):
        a = rest[i]
        if a == "--replace":
            replace = True
        elif a in ("--date", "--note") and cmd == "snapshot":
            if i + 1 >= len(rest):
                print("ERROR: %s needs a value." % a, file=sys.stderr)
                return 2
            if a == "--date":
                date = rest[i + 1]
            else:
                note = rest[i + 1]
            i += 1
        elif a.startswith("--") or (a == "--replace" and cmd == "list"):
            print(__doc__, file=sys.stderr)
            return 2
        else:
            pos.append(a)
        i += 1
    if len(pos) > 1 or (cmd == "list" and replace):
        print(__doc__, file=sys.stderr)
        return 2
    path = os.path.abspath(pos[0] if pos else os.path.join(HERE, "..", "audit-overview.html"))
    if not os.path.isfile(path):
        print("ERROR: %s not found." % path, file=sys.stderr)
        return 1
    return snapshot(path, date, note, replace) if cmd == "snapshot" else listing(path)


if __name__ == "__main__":
    sys.exit(main())
