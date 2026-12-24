#!/usr/bin/env python3
"""Starts an audit: runs the five collecting tools one after the other and sums them up.

Usage:
    python3 -I tools/audit.py start [--session ID] [--page PATH]

    --session   id of the running session; tools/count_mcp_usage.py then reports its share separately
    --page      the overview page (default: ../audit-overview.html next to this script)

The full outputs, with notes and errors, go to reports/ in the folder of the page and replace those of the
previous run:
    diff.txt         tools/diff_inventory.py     what changed since the last audit
    inventory.tsv    tools/inventory.py          everything installed (the table only)
    inventory.txt    tools/inventory.py          the same with the summary and notes
    versions.txt     tools/check_versions.py     offline version check of local plugins
    usage.txt        tools/count_usage.py        skills, commands, agents, MCP servers
    mcp_usage.txt    tools/count_mcp_usage.py    MCP calls per server
They describe your personal setup: never put them into a public repository. The screen shows one line per tool.
Nothing else is written; the page stays as it is.

If a tool fails, the others still run. Exit codes: 0 all tools ran, 1 at least one failed (or the folder cannot
be written), 2 usage error. No network. Standard library only.
"""
import argparse
import collections
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(os.path.dirname(os.path.abspath(__file__)))


def run(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(HERE / script)] + [str(a) for a in args],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


def count_text(counts):
    return ", ".join("%s %d" % (k, n) for k, n in counts.items()) or "none"


def sum_diff(out):
    counts, group = collections.OrderedDict(), None
    for ln in out.splitlines():
        if ln.startswith("    - "):
            counts[group] = counts.get(group, 0) + 1
        elif ln and not ln.startswith(" "):
            group = ln
    return "%d change(s) since the last audit%s" % (sum(counts.values()), " (%s)" % count_text(counts) if counts else "")


def sum_inventory(out):
    counts = collections.OrderedDict()
    for ln in out.splitlines()[1:]:
        if not ln.strip():
            break
        kind = ln.split("\t")[0]
        counts[kind] = counts.get(kind, 0) + 1
    return "%d entries%s" % (sum(counts.values()), " (%s)" % count_text(counts) if counts else "")


def sum_versions(out):
    states = re.findall(r"^  status: ([a-z -]+?)(?: - .*)?$", out, re.M)
    return "%d plugin(s) with a newer version, %d unknown, %d checked" % (
        states.count("newer available"), states.count("unknown"), len(states))


def period(out):
    m = re.search(r"^PERIOD (\S+) (\S+)", out, re.M)
    return "%s to %s" % m.groups() if m and m.group(1) != "-" else "no sessions found"


def sum_usage(out):
    return "counted period: %s" % period(out)


def sum_mcp(out):
    lines = out.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith("server\t")), len(lines))
    return "%d MCP server(s) with calls, counted period: %s" % (len([x for x in lines[start + 1:] if x.strip()]), period(out))


def stamp(path):
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None


def start(page, session):
    reports = page.parent / "reports"
    if not page.is_file():
        print("ERROR: %s not found." % page, file=sys.stderr)
        return 1
    tsv = reports / "inventory.tsv"
    jobs = [("Changes", "diff_inventory.py", [page], "diff.txt", sum_diff),
            ("Inventory", "inventory.py", [tsv], "inventory.txt", sum_inventory),
            ("Versions", "check_versions.py", [], "versions.txt", sum_versions),
            ("Usage", "count_usage.py", [], "usage.txt", sum_usage),
            ("MCP usage", "count_mcp_usage.py", [session] if session else [], "mcp_usage.txt", sum_mcp)]
    try:
        reports.mkdir(exist_ok=True)
    except OSError as e:
        print("ERROR: cannot create %s: %s" % (reports, e), file=sys.stderr)
        return 1
    print("Audit data in %s:" % reports)
    failed = []
    for title, script, args, name, summary in jobs:
        old = stamp(tsv)
        rc, out, err = run(script, *args)
        why = ""
        if rc not in ((0, 1) if script == "diff_inventory.py" else (0,)):
            why = "exit code %d" % rc
        elif script == "inventory.py" and stamp(tsv) in (None, old):
            why = "inventory.tsv was not written"
        try:
            with open(reports / name, "w", encoding="utf-8") as f:
                f.write(out + ("\n--- notes and errors ---\n" + err if err.strip() else ""))
        except OSError as e:
            why = why or "cannot write %s: %s" % (name, e.strerror)
        if why:
            failed.append(script)
            last = err.strip().splitlines()[-1:] or [""]
            print("  %-10s FAILED: %s (%s) %s" % (title, script, why, last[0]))
        else:
            print("  %-10s %s  [%s]" % (title, summary(out), "inventory.tsv, " + name if script == "inventory.py" else name))
    if failed:
        print("%d of %d tools failed: %s" % (len(failed), len(jobs), ", ".join(failed)))
        return 1
    print("All %d tools ran." % len(jobs))
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = list(sys.argv[1:] if argv is None else argv)
    if any(a in ("-h", "--help") for a in args):
        print(__doc__)
        return 0
    ap = argparse.ArgumentParser(prog="audit.py", add_help=False, allow_abbrev=False)
    ap.add_argument("command", choices=("start",))
    ap.add_argument("--session")
    ap.add_argument("--page", default=str(HERE.parent / "audit-overview.html"))
    a = ap.parse_args(args)
    return start(Path(a.page).expanduser().absolute(), a.session)


if __name__ == "__main__":
    sys.exit(main())
