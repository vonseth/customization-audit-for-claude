#!/usr/bin/env python3
"""Loads or removes the fictional sample data in audit-overview.html.

Usage:  python3 -I tools/sample_data.py load   [path-to-html]
        python3 -I tools/sample_data.py remove [path-to-html]
        python3 -I tools/sample_data.py status [path-to-html]
        Default page: ../audit-overview.html (relative to this script).

load    writes the blocks of examples/sample-data.json into the page and runs tools/build_overview.py.
        Refuses (message, exit 1, page unchanged) if the page already holds real data, i.e. any
        non-empty data block while data-meta does not carry "sample": true.
remove  empties all data blocks (back to the empty state of a fresh checkout) and rebuilds.
        Refuses if the page holds real data (it only removes sample data).
status  prints whether sample data is loaded.

Standard library only.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True  # leave no __pycache__ folders behind
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "..", "examples", "sample-data.json")
BUILDER = os.path.join(HERE, "build_overview.py")
BLOCKS = ["meta", "plugins", "claudeai-skills", "mcp", "builtin", "candidates", "overlaps", "open-items", "tokens",
          "history"]
EMPTY = {"meta": {"as_of": None, "schema_version": 1}, "plugins": [], "claudeai-skills": [], "mcp": [], "builtin": [], "candidates": [],
         "overlaps": {"measured_on": None, "fields": []}, "open-items": [], "tokens": None, "history": []}


def load_schema():
    """tools/schema.py by file path (isolated mode has no import path to this folder)."""
    spec = importlib.util.spec_from_file_location("schema", os.path.join(HERE, "schema.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SCHEMA = load_schema()
assert EMPTY["meta"]["schema_version"] == SCHEMA.CURRENT


def pattern(name):
    return re.compile(r'(<script type="application/json" id="data-%s">)(.*?)(</script>)' % re.escape(name), re.S)


def read_blocks(html):
    out = {}
    for name in BLOCKS:
        m = pattern(name).search(html)
        if not m:
            raise SystemExit("ERROR: JSON block #data-%s not found in the page." % name)
        try:
            out[name] = json.loads(m.group(2))
        except ValueError as e:
            raise SystemExit("ERROR: JSON block #data-%s is not valid JSON: %s" % (name, e))
    return out


def is_sample(blocks):
    meta = blocks["meta"]
    return isinstance(meta, dict) and meta.get("sample") is True


def has_real_data(blocks):
    if is_sample(blocks):
        return False
    for n in BLOCKS:
        cur = blocks[n]
        if n == "meta" and isinstance(cur, dict):  # the version stamp alone is not data
            cur = {k: v for k, v in cur.items() if k != "schema_version"}
            if cur == {k: v for k, v in EMPTY[n].items() if k != "schema_version"}:
                continue
        if cur != EMPTY[n]:
            return True
    return False


def write_blocks(html, values):
    for name in BLOCKS:
        text = json.dumps(values[name], ensure_ascii=False).replace("</", "<\\/")
        html = pattern(name).sub(lambda m: m.group(1) + text + m.group(3), html, count=1)
    return html


def build(path):
    return subprocess.call([sys.executable, "-I", BUILDER, path])


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(errors="backslashreplace")
    args = sys.argv[1:]
    if any(a in ("-h", "--help") for a in args):
        print(__doc__)
        return 0
    if not args or args[0] not in ("load", "remove", "status") or len(args) > 2:
        print(__doc__, file=sys.stderr)
        return 2
    cmd = args[0]
    path = os.path.abspath(args[1] if len(args) > 1 else os.path.join(HERE, "..", "audit-overview.html"))
    with open(path, encoding="utf-8", newline="") as f:
        html = f.read()
    blocks = read_blocks(html)
    if cmd == "status":
        print("sample data is loaded" if is_sample(blocks) else "no sample data loaded")
        return 0
    if has_real_data(blocks):
        print("ERROR: the page already holds real data (non-empty blocks without \"sample\": true). "
              "Nothing was changed.", file=sys.stderr)
        return 1
    if cmd == "load":
        with open(SAMPLE, encoding="utf-8") as f:
            sample = json.load(f)
        if not isinstance(sample, dict) or not isinstance(sample.get("meta"), dict) or sample["meta"].get("sample") is not True:
            print("ERROR: examples/sample-data.json must carry meta.sample = true. Nothing was changed.", file=sys.stderr)
            return 1
        values = SCHEMA.migrate({n: sample[n] for n in BLOCKS}, SCHEMA.version_of(sample))
    else:
        values = EMPTY
    new = write_blocks(html, values)
    if new != html:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)
    rc = build(path)
    if rc != 0:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(html)
        print("ERROR: the build failed; the page was restored.", file=sys.stderr)
        return 1
    print("sample data loaded" if cmd == "load" else "sample data removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
