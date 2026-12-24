#!/usr/bin/env python3
"""Loads or removes the fictional sample data of an overview page.

Usage:  python3 -I tools/sample_data.py load   [path-to-html]
        python3 -I tools/sample_data.py remove [path-to-html]
        python3 -I tools/sample_data.py status [path-to-html]
        Default page: ../audit-overview.html (relative to this script).

Where the data of a page is: in audit-data.json next to the page (data folder of the plugin). Only if that file
does not exist, the data blocks inside the page count (this repository and copies from before 2.0.0). All tools
read and write through load_blocks() and save_blocks() below; only tools/setup_data.py creates the file.

load    writes the blocks of examples/sample-data.json there and runs tools/build_overview.py.
        Refuses (message, exit 1, nothing changed) if there already is real data, i.e. any
        non-empty data block while meta does not carry "sample": true.
remove  empties all data blocks (back to the empty state) and rebuilds.
        Refuses if there is real data (it only removes sample data).
status  prints whether sample data is loaded.

Standard library only.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True  # leave no __pycache__ folders behind
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLE = os.path.join(HERE, "..", "examples", "sample-data.json")
BUILDER = os.path.join(HERE, "build_overview.py")
DATA = "audit-data.json"
BLOCKS = ["meta", "plugins", "claudeai-skills", "mcp", "builtin", "candidates", "overlaps", "open-items", "tokens",
          "history"]
EMPTY = {"meta": {"as_of": None, "schema_version": 2}, "plugins": [], "claudeai-skills": [], "mcp": [], "builtin": [], "candidates": [],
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


def data_path(page):
    """audit-data.json next to the page."""
    return os.path.join(os.path.dirname(os.path.abspath(page)), DATA)


def has_data_file(page):
    return os.path.lexists(data_path(page))  # a broken link counts, so it is reported instead of ignored


def read_text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    """Through a temporary file, so nobody reads half a file. Keeps the permissions; a new file is private."""
    mode = os.stat(path).st_mode & 0o777 if os.path.exists(path) else 0o600
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def data_text(values):
    return json.dumps({n: values[n] for n in BLOCKS}, ensure_ascii=False, indent=2) + "\n"


def read_data_file(path):
    """The blocks of an audit-data.json. ValueError if it is damaged; only "history" may be missing."""
    try:
        raw = json.loads(read_text(path))
    except (OSError, ValueError, RecursionError) as e:
        raise ValueError("cannot read %s: %s" % (path, e))
    if not isinstance(raw, dict):
        raise ValueError("%s must hold a JSON object with the blocks %s" % (path, ", ".join(BLOCKS)))
    unknown = [k for k in raw if k not in BLOCKS]
    missing = [n for n in BLOCKS if n not in raw and n != "history"]
    if unknown or missing:
        raise ValueError("%s: %s" % (path, "; ".join(
            "%s block(s): %s" % (what, ", ".join(names)) for what, names in (("unknown", unknown), ("missing", missing)) if names)))
    return {n: raw.get(n, EMPTY[n]) for n in BLOCKS}


def load_blocks(page):
    """The data of a page: audit-data.json next to it, else the blocks in the page."""
    if not has_data_file(page):
        return read_blocks(read_text(page))
    try:
        return read_data_file(data_path(page))
    except ValueError as e:
        raise SystemExit("ERROR: %s" % e)


def change_page(html, values):
    """Like write_blocks(), but a block whose content stays the same keeps its exact text."""
    old = read_blocks(html)
    for name in BLOCKS:
        text = json.dumps(values[name], ensure_ascii=False)
        if text != json.dumps(old[name], ensure_ascii=False):
            html = pattern(name).sub(lambda m: m.group(1) + text.replace("</", "<\\/") + m.group(3), html, count=1)
    return html


def changed_source(page, values):
    """(path, new text) of the file that holds the data of the page."""
    if has_data_file(page):
        return data_path(page), data_text(values)
    return page, change_page(read_text(page), values)


def save_blocks(page, values):
    """Writes the data where load_blocks() reads it and builds the page. Returns (exit code, output) of the
    builder; if it fails, the data file and the page are as before."""
    if os.path.islink(data_path(page)):
        raise SystemExit("ERROR: %s is a symbolic link; replace it with the real file first" % data_path(page))
    if not os.path.isfile(page):
        raise SystemExit("ERROR: the page %s was not found (/customization-audit:audit builds it again)" % page)
    target, new = changed_source(page, values)
    before = {p: read_text(p) for p in {page, target}}
    try:
        if new != before[target]:
            write_text(target, new)
        res = subprocess.run([sys.executable, "-I", BUILDER, page], capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
        ok = res.returncode == 0
    except BaseException:
        restore(before)
        raise
    if not ok:
        restore(before)
    return res.returncode, (res.stdout + res.stderr).strip()


def restore(before):
    for path, text in before.items():
        if read_text(path) != text:
            write_text(path, text)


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
    blocks = load_blocks(path)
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
    rc, out = save_blocks(path, values)
    if rc != 0:
        print("ERROR: the build failed; the page was restored.\n" + out, file=sys.stderr)
        return 1
    print(out)
    print("sample data loaded" if cmd == "load" else "sample data removed")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as e:
        sys.exit("ERROR: %s" % e)
