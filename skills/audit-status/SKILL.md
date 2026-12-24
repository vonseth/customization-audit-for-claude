---
name: audit-status
description: Show how old your last customization audit is, what changed since then and what is still open (read-only).
disable-model-invocation: true
---

# Audit status

This skill writes nothing: no file, no build, no `setup_data.py` without `--where`. Answer in the language the user writes in.

1. Run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py" --where`. It prints the data folder `<data>`; the page is `<data>/audit-overview.html`. If the page does not exist, answer "No audit yet" with the hint `/customization-audit:audit`, and stop.
2. Run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" status "<data>/audit-overview.html"`. If sample data is loaded, say only that, and that it is removed with `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" remove "<data>/audit-overview.html"`, and stop.
3. Date of the last audit: the last date of `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/history.py" list "<data>/audit-overview.html"`; without a snapshot, `as_of` in the block `data-meta` of the page (`sed -n '/id="data-meta"/,/<\/script>/p' "<data>/audit-overview.html"`). If there is neither, say "No audit yet" and go to step 5.
4. Show the date, its age in days, and the result of `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/diff_inventory.py" "<data>/audit-overview.html"`. Exit code 1 means "changes found", not an error; 2 is an error.
5. Open items, both sources shown separately (say "none" for an empty one):
   - on the page: the block `data-open-items` (`sed -n '/id="data-open-items"/,/<\/script>/p' "<data>/audit-overview.html"`);
   - in the notes: the section "Status and open items" of `<data>/notes.md`. A line `Artifact: <link>` there is not an open item: show it separately as "Published overview" with the link. Without such a line say nothing about it. Do not open or update the artifact.

Keep it short. If there are changes or the audit is several months old, suggest `/customization-audit:audit`; start nothing yourself.
