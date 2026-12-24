---
name: audit-decide
description: Record a decision about one of your Claude customizations in the audit data (overview page, report, notes).
argument-hint: "<customization> <decision>"
disable-model-invocation: true
---

# Record a decision

Decision of the user: $ARGUMENTS

- `<plugin>` = `${CLAUDE_PLUGIN_ROOT}` (this plugin: tools, guides; never write there)
- `<data>` = the folder printed by `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py" --where` (`audit-data.json`, page, `notes.md`, `reports/`)

Answer in the language the user writes in.

1. Run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py"`. If it ends with exit code 1, show the message, correct the data only after the user agrees, and run it again before you go on.
2. Read `${CLAUDE_PLUGIN_ROOT}/skills/audit/rules.md`; the rules are binding.
3. Take from the message: the name, the decision (`keep`, `remove` or `disable`) and the reason. Ask if one of them is missing or unclear. If `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" status "<data>/audit-overview.html"` reports sample data, or `<data>/audit-data.json` holds no data, say so and stop: a decision needs an audit first (`/customization-audit:audit`).
4. **Recording is not doing.** `decide.py` changes only the documentation, never an installed customization. Record `remove` or `disable` only when that is already true and checked. If it is not, say what would be done and do it only after an explicit yes, with a backup first (rules 1, 6 and 9). Candidates are not installed, so `remove` can be recorded at once.
5. Record it with one command:
   `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/decide.py" "<name>" <keep|remove|disable> --reason "<reason>" --page "<data>/audit-overview.html"`
   It writes `audit-data.json`, the page, `reports/audit-report.md` and `notes.md`; the entry counts as discussed from then on and leaves the list "Clean-up candidates". With exit code 1 nothing was written: if several entries match, ask which one is meant and add the options it names; if a reason is too long, propose a shorter one.
6. Report briefly what was recorded where. After `remove` and `disable` mention that the token values must be measured again.
7. If `<data>/notes.md` holds a line `Artifact: <link>`, follow the section "The overview as a private artifact" of the rules (one question, only with a fitting tool). Without that line do not ask.
