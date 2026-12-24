---
name: audit-decide
description: Record a decision about one of your Claude customizations in the audit data (overview page, report, notes).
argument-hint: "<customization> <decision>"
disable-model-invocation: true
---

# Record a decision

Decision of the user: $ARGUMENTS

- `<plugin>` = `${CLAUDE_PLUGIN_ROOT}` (this plugin: tools, guides; never write there)
- `<data>` = the folder printed by `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py" --where` (page, `notes.md`, `reports/`)

Answer in the language the user writes in.

1. Run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py"`. If it ends with exit code 1, show the message, correct the data only after the user agrees, and run it again before you go on.
2. Read `${CLAUDE_PLUGIN_ROOT}/skills/audit/rules.md`; the rules are binding.
3. Find the customization in the data blocks of `<data>/audit-overview.html`. If the name is missing, matches several entries or the decision is unclear, ask. If `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" status "<data>/audit-overview.html"` reports sample data, or the page holds no data, say so and stop: a decision needs an audit first (`/customization-audit:audit`).
4. Record the decision (rules 4, 5 and 13):
   - the matching row in the data block (`discussed`, and `status`, `recommendation` or `removal_reason` if the decision changes them), then `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/build_overview.py" "<data>/audit-overview.html"` and the same with `check_overview.py`;
   - a line with the date in the section "Changes made" of `<data>/reports/audit-report.md` (create file and section if missing);
   - if the customization is kept deliberately, a row in the table of `<data>/notes.md`.
5. **Recording is not doing.** Set `status` to removed or disabled only when that is already true. If the decision means that something is to be uninstalled, disabled or changed, say what would be done and do it only after an explicit yes, with a backup first (rules 1, 6 and 9).
6. Report briefly what was recorded where.
