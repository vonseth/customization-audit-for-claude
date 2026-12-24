---
name: audit
description: Run or continue an audit of your Claude customizations (plugins, skills, MCP servers); with --from, move the data of an older project copy into the data folder.
argument-hint: "[--from <old project folder> | what you want to do]"
disable-model-invocation: true
---

# Customization audit

Arguments of the user: $ARGUMENTS

- `<plugin>` = `${CLAUDE_PLUGIN_ROOT}` (this plugin: tools, guides; never write there)
- `<data>` = the folder printed by `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py" --where` (`audit-data.json`, page, `notes.md`, `reports/`)

Answer in the language the user writes in.

## 1. Data folder

**With `--from <folder>`:** run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py" --from "<folder>"`, show the user what was taken over, where the data folder is and that the old folder was not changed, and **stop**. An audit starts only with the next call.

**Otherwise:** run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/setup_data.py"`.

If the command ends with exit code 1, the data is unchanged. Show the user its message. Correct the data in `<data>/audit-data.json` (if it does not exist yet: in the data blocks of the page) only after the user agrees, then run the command again. If it says that the page and `audit-data.json` hold different data, explain both ways it names and let the user choose; rename a file only after that, never delete one. Do not go on before it succeeds. The place of the data folder is fixed; do not offer another one.

## 2. Rules

Read `${CLAUDE_PLUGIN_ROOT}/skills/audit/rules.md` completely. The rules are binding. They also say how paths in the guides are to be read here.

## 3. First run

If `<data>/audit-data.json` holds no data (all blocks empty) and no sample, ask the user **once**: "Do you want to see the sample overview first (fictional data), or start your first audit right away?"

- Sample first: run `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" load "<data>/audit-overview.html"`, tell the user to open the page and explain what they see. The sample is now in `<data>/audit-data.json` and on the page, so do not call that file empty or untouched; `notes.md` and the reports are unchanged. When they are done, run the same command with `remove` instead of `load`.
- `python3 -I -B "${CLAUDE_PLUGIN_ROOT}/tools/sample_data.py" status "<data>/audit-overview.html"` shows whether the sample is loaded. Remove it before the real audit.

## 4. Audit or single request

Read `<data>/notes.md` (decisions and status). If the arguments name a single request (for example "what changed since the last audit?", "add this candidate: ...", "export my data"), do only that, under the same rules.

Otherwise follow `${CLAUDE_PLUGIN_ROOT}/docs/review-guide.md` with the path mapping of the rules. If the notes show an audit in progress, continue it at that point.
