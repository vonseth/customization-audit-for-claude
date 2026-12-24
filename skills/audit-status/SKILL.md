---
name: audit-status
description: Show how old your last customization audit is, what changed since then and what is still open (read-only).
disable-model-invocation: true
---

# Audit status

This skill writes nothing: no file, no build, no `setup_data.py` without `--where`. Answer in the language the user writes in.

1. Run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py" --where`. It prints the data folder `<data>`; the data is in `<data>/audit-data.json`, the page built from it is `<data>/audit-overview.html`. If neither exists, answer "No audit yet" with the hint `/customization-audit:audit`, and stop. If only the page is missing, say so, add that `/customization-audit:audit` builds it again, and stop. If only `audit-data.json` is missing, the data is still in the page (version 2.0.0).
2. Run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" status "<data>/audit-overview.html"`. If sample data is loaded, say only that, and that it is removed with `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" remove "<data>/audit-overview.html"`, and stop.
3. Date of the last audit: the last date of `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/history.py" list "<data>/audit-overview.html"`; without a snapshot, `as_of`:
   - `audit-data.json` exists: `python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1],encoding="utf-8"))["meta"].get("as_of"))' "<data>/audit-data.json"`
   - otherwise the block `data-meta` of the page: `sed -n '/id="data-meta"/,/<\/script>/p' "<data>/audit-overview.html"`

   If there is neither, say "No audit yet" and go to step 5.
4. Show the date, its age in days, and the result of `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/diff_inventory.py" "<data>/audit-overview.html"`. Exit code 1 means "changes found", not an error; 2 is an error.
5. Open items, both sources shown separately (say "none" for an empty one):
   - in the data: `python3 -I -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1],encoding="utf-8"))["open-items"],ensure_ascii=False))' "<data>/audit-data.json"`; without that file the block `data-open-items` of the page (`sed -n '/id="data-open-items"/,/<\/script>/p' "<data>/audit-overview.html"`);
   - in the notes: the section "Status and open items" of `<data>/notes.md`. A line `Artifact: <link>` there is not an open item: show it separately as "Published overview" with the link. Without such a line say nothing about it. Do not open or update the artifact.
6. Only if `audit-data.json` exists: `grep -E 'id="data-(plugins|claudeai-skills|mcp|builtin|candidates|open-items|tokens|history)">' "<data>/audit-overview.html" | grep -vcE '>(\[\]|null)</script>'` counts filled data blocks in the page. If it prints more than 0 (exit code 1 with 0 is normal), add one sentence: the page holds data of its own besides `audit-data.json`, the status above is that of `audit-data.json`, and `/customization-audit:audit` clears this up.

Keep it short. If there are changes or the audit is several months old, suggest `/customization-audit:audit`; start nothing yourself.
