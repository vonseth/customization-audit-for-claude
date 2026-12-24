#!/usr/bin/env python3
"""Moves audit data into the overview, or writes its data out to a file.

Usage:  python3 -I tools/import_data.py <file.json> [--replace] [path-to-html]
        python3 -I tools/import_data.py --export <file.json> [--force] [path-to-html]
        python3 -I tools/import_data.py -h       # this text (reads nothing)
        Default page: ../audit-overview.html (relative to this script).

The data of a page is in audit-data.json next to it; only if that file does not exist, in the data blocks of the page.

import   Reads <file.json> (same shape as examples/sample-data.json: the ten blocks meta, plugins,
         claudeai-skills, mcp, builtin, candidates, overlaps, open-items, tokens, history; a missing block is
         treated as empty, unknown keys are errors; meta.schema_version missing = schema 0, migrated to the
         current one by tools/schema.py, a newer one than the tools know is an error). First builds a temporary copy of the page
         with the new data; any schema error is reported and nothing is touched. Then writes the
         data and runs tools/build_overview.py. Refuses (nothing changed) if the page
         already holds data, sample or real, unless --replace is given. <file.json> is never modified.
--export Writes the current data to <file.json> in the same format (backup, or moving
         your data to another computer). Refuses to write to the page or to a file named audit-data.json (also through
         a symlink or with different letter case) and refuses to overwrite an existing file unless --force
         is given. The build uses the folder assets/ next to the page, or the one next to tools/.

Errors go to stderr: exit 1 = refused or failed (nothing changed), exit 2 = usage error, exit 0 = ok.

Standard library only.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True  # leave no __pycache__ folders behind
HERE = os.path.dirname(os.path.abspath(__file__))
BUILDER = os.path.join(HERE, "build_overview.py")


def load_sample_tools():
    """Reuses the block helpers of tools/sample_data.py (isolated mode has no import path to this folder)."""
    spec = importlib.util.spec_from_file_location("sample_data", os.path.join(HERE, "sample_data.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SD = load_sample_tools()
SCHEMA = SD.SCHEMA
BLOCKS = SD.BLOCKS
EMPTY = SD.EMPTY


def holds_data(blocks):
    if SD.is_sample(blocks):
        return True
    for n in BLOCKS:
        if n == "meta":
            meta = blocks[n]
            if isinstance(meta, dict) and (meta.get("as_of") or meta.get("sample")):
                return True
        elif blocks[n] != EMPTY[n]:
            return True
    return False


def load_input(path):
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        raise SystemExit("ERROR: cannot read %s: %s" % (path, e))
    if not isinstance(raw, dict):
        raise SystemExit("ERROR: %s must hold a JSON object with the blocks %s." % (path, ", ".join(BLOCKS)))
    unknown = [k for k in raw if k not in BLOCKS]
    if unknown:
        raise SystemExit("ERROR: unknown key(s) in %s: %s (allowed: %s)" % (path, ", ".join(unknown), ", ".join(BLOCKS)))
    blocks = {n: raw.get(n, EMPTY[n]) for n in BLOCKS}
    try:  # files without schema_version count as schema 0 and are migrated to the current one
        return SCHEMA.migrate(blocks, SCHEMA.version_of(blocks))
    except ValueError as e:
        raise SystemExit("ERROR: %s: %s" % (path, e))


def build(path):
    return subprocess.run([sys.executable, "-I", BUILDER, path], capture_output=True, text=True)


def find_assets(page_path):
    """assets/ next to the page, else next to tools/ (as in build_overview.py); None if neither exists."""
    for base in (os.path.dirname(page_path), os.path.dirname(HERE)):
        if os.path.isdir(os.path.join(base, "assets")):
            return os.path.join(base, "assets")
    return None


def validate(page_path, values):
    """Builds the new data into a temporary copy of the page (with its assets); returns the builder result."""
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(find_assets(page_path), os.path.join(tmp, "assets"))
        copy = os.path.join(tmp, "audit-overview.html")
        shutil.copyfile(page_path, copy)
        target, text = SD.changed_source(page_path, values)
        SD.write_text(os.path.join(tmp, SD.DATA) if target == SD.data_path(page_path) else copy, text)
        return build(copy)


def counts(values):
    pl, sk, mc, ca, ov = values["plugins"], values["claudeai-skills"], values["mcp"], values["candidates"], values["overlaps"]
    return [
        ("plugins and own skills", len(pl), "%d installed, %d disabled, %d removed" % (
            sum(1 for r in pl if r.get("status") == "installed"), sum(1 for r in pl if r.get("status") == "disabled"),
            sum(1 for r in pl if r.get("status") == "removed"))),
        ("claude.ai skills", len(sk), "%d active, %d removed" % (
            sum(1 for r in sk if r.get("status") == "active"), sum(1 for r in sk if r.get("status") == "removed"))),
        ("MCP servers", len(mc), "%d connected, %d not signed in, %d removed" % (
            sum(1 for r in mc if r.get("status") == "connected"), sum(1 for r in mc if r.get("status") == "not_signed_in"),
            sum(1 for r in mc if r.get("status") == "removed"))),
        ("built-in", len(values["builtin"]), ""),
        ("candidates", len(ca), "%d still listed, %d in the removed archive" % (
            sum(1 for r in ca if not r.get("removal_reason")), sum(1 for r in ca if r.get("removal_reason")))),
        ("overlap topics", len(ov.get("fields", [])), "%d members" % sum(len(f.get("members", [])) for f in ov.get("fields", []))),
        ("open items", len(values["open-items"]), ""),
        ("tokens", 1 if values["tokens"] else 0, ""),
        ("history snapshots", len(values["history"]), ""),
    ]


def do_import(src, page, replace):
    if not os.path.isfile(page):
        print("ERROR: the page %s was not found. Nothing was changed." % page, file=sys.stderr)
        return 1
    if find_assets(page) is None:
        print("ERROR: the folder assets/ is missing, both next to the page and next to tools/ (it holds the styles and "
              "fonts the build needs). Nothing was changed. Reinstall the plugin.", file=sys.stderr)
        return 1
    blocks = SD.load_blocks(page)
    if holds_data(blocks) and not replace:
        print("ERROR: the page already holds data (sample or your own). Nothing was changed.\n"
              "Use --replace to overwrite it. Tip: save the current data first with\n"
              "  python3 -I tools/import_data.py --export backup.json", file=sys.stderr)
        return 1
    values = load_input(src)
    res = validate(page, values)
    if res.returncode != 0:
        print("ERROR: the data does not fit the schema; nothing was changed.\n" + res.stdout.strip() + res.stderr.strip(),
              file=sys.stderr)
        return 1
    rc, out = SD.save_blocks(page, values)
    if rc != 0:
        print("ERROR: the build failed; the page was restored.\n" + out, file=sys.stderr)
        return 1
    print("Imported %s into %s" % (src, page))
    for label, n, extra in counts(values):
        print("  %-24s %3d  %s" % (label, n, extra))
    if values["meta"].get("sample"):
        print("Note: meta.sample is true, so the page shows the sample notice.")
    print("As of: %s" % (values["meta"].get("as_of") or "-"))
    print("Next steps:\n  python3 -I tools/check_overview.py      # check the page\n"
          "  open audit-overview.html in your browser\n"
          "  keep the JSON file as your backup; it is not modified")
    return 0


def same_file(a, b):
    """True if a and b are the same file (symlinks, hard links, letter case on case-insensitive disks)."""
    if os.path.exists(a) and os.path.exists(b):
        return os.path.samefile(a, b)
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def do_export(dest, page, force=False):
    data = SD.data_path(page)
    if same_file(dest, page) or same_file(dest, data) or os.path.basename(dest).lower() == SD.DATA:
        print("ERROR: the export file must not be the page itself or a file named %s." % SD.DATA, file=sys.stderr)
        return 1
    if os.path.lexists(dest) and not force:
        print("ERROR: %s already exists. Nothing was written. Use --force to overwrite it." % dest, file=sys.stderr)
        return 1
    blocks = SD.load_blocks(page)
    blocks = SCHEMA.migrate(blocks, SCHEMA.version_of(blocks))  # always written with schema_version
    try:
        summary = counts(blocks)  # before writing: fails if a block has the wrong type
    except (TypeError, AttributeError):
        print("ERROR: the data of %s is damaged (a block has the wrong type). Nothing was written.\n"
              "This command names the place:\n  python3 -I tools/build_overview.py \"%s\"" % (page, page), file=sys.stderr)
        return 1
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(blocks, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Exported the data of %s to %s" % (page, dest))
    for label, n, extra in summary:
        print("  %-24s %3d  %s" % (label, n, extra))
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    args = sys.argv[1:]
    if any(a in ("-h", "--help") for a in args):
        print(__doc__)
        return 0
    replace = "--replace" in args
    export = "--export" in args
    force = "--force" in args
    rest = [a for a in args if a not in ("--replace", "--export", "--force")]
    if (not rest or len(rest) > 2 or any(a.startswith("-") and a != "-" for a in rest) or (export and replace)
            or (force and not export)):
        print(__doc__, file=sys.stderr)
        return 2
    page = os.path.abspath(rest[1] if len(rest) > 1 else os.path.join(HERE, "..", "audit-overview.html"))
    try:
        if export:
            return do_export(rest[0], page, force)
        return do_import(rest[0], page, replace)
    except (ValueError, OSError) as e:  # bad JSON or structure, unreadable or unwritable files
        print("ERROR: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
