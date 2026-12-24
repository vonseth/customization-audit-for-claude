# Rules of the customization audit

`<plugin>` and `<data>` are the two folders named in the skill that sent you here.

## How to read paths in the guides

The guides in `<plugin>/docs/` use short paths, as if tools and data were in one folder. This mapping is binding for every guide and brief:

| In a guide | Here |
|---|---|
| `tools/<name>.py` | `<plugin>/tools/<name>.py`, started as `python3 -I -B "<plugin>/tools/<name>.py"` (`-B`: no cache files in the plugin folder) |
| `docs/`, `examples/`, `assets/` | the folder of the same name in `<plugin>` |
| `reports/`, `<workdir>` | `<data>/reports/` |
| `audit-overview.html`, "the page" | `<data>/audit-overview.html` |
| "the data", "data block" | `<data>/audit-data.json` |
| `notes.md` | `<data>/notes.md` |

**Always pass the absolute path of the page.** Without it the tools use the page inside the plugin. Put paths in quotes.

| Tool | Call |
|---|---|
| `audit.py` | `start --session <id of this session, if known> --page "<data>/audit-overview.html"` |
| `decide.py` | `<name> keep\|remove\|disable --reason "<text>" --page "<data>/audit-overview.html"` |
| `diff_inventory.py` | `"<data>/audit-overview.html"` |
| `inventory.py` | `"<data>/reports/inventory.tsv"` |
| `build_overview.py`, `check_overview.py` | `"<data>/audit-overview.html"` |
| `history.py` | `snapshot "<data>/audit-overview.html"`, `list "<data>/audit-overview.html"` |
| `sample_data.py` | `load`, `remove` or `status`, then `"<data>/audit-overview.html"` |
| `import_data.py` | `<file.json> "<data>/audit-overview.html"`, `--export <file.json> "<data>/audit-overview.html"` |
| `mcp_cost.py` | `<file> --write "<data>/audit-overview.html"` |
| `count_usage.py`, `count_mcp_usage.py`, `check_versions.py`, `check_desktop_plugin.py`, `backup.py` | no page needed |

Sub-agents know neither folder nor mapping: write the absolute paths into every brief.

**By hand you change only `<data>/audit-data.json`,** then build and check the page. It is one JSON object; a block that the guides or messages call `data-<name>` is the key `<name>` there. The tools find it next to the page, so they still get the path of the page. The page itself is only the result: `setup_data.py` replaces it at the next call, after a backup, and its own data blocks stay empty. If `setup_data.py` ends with exit code 1, show the message, correct the data only after the user agrees, and run it again.

## Working rules

1. **No change without explicit consent.** List first, explain, ask, then act.
2. **Explanations follow `docs/explanation-template.md`,** one package at a time, then wait for the answer.
3. **Sub-agents with the smallest fitting model** (small for mechanical work, mid-size for judgement), in parallel where independent; briefs in `docs/agent-briefs.md`. At the end an **independent quality gate** by a separate agent.
4. **After each decision** run `decide.py` once: it changes the row in the data, sets the "As of" date, builds and checks the page, adds the line to the report and updates the table in `notes.md`. It only records and never uninstalls anything: run it for `remove` and `disable` after the change was made and checked. Give the reason in English with `--reason` and in German with `--reason-de` if you know both, otherwise only `--reason`. If it refuses, nothing was written: follow its message. A decided entry leaves the list "Clean-up candidates" (`discussed` becomes true, also for claude.ai skills). Measured token values stay manual work.
5. **Log every other change** (update, configuration, tidying) as a line in the last section "Changes made" of `<data>/reports/audit-report.md`; the heading stays English in every report.
6. **Back up before every change:** run `backup.py create <reason> <paths>` first (goes to `~/.claude/backups/<reason>-<date>/` with a manifest); check the result after every change. `backup.py restore` asks the user for a confirmation: never pass `--yes` and never answer that question yourself. Old backup folders without a manifest are restored by hand.
7. **Measure, don't guess.** Count or measure numbers (tokens are about characters divided by 3.7); mark estimates as estimates.
8. **Keep the overview current.** Before an audit counts as finished, run `check_overview.py "<data>/audit-overview.html" --strict --inventory "<data>/reports/inventory.tsv"` (create the file first with `inventory.py`) and fix everything it reports.
9. **Desktop-app plugins and claude.ai skills** are removed by the user in the app; local plugins by Claude with the `claude plugin` command. Never uninstall Claude Code with Homebrew `--zap`.
10. **Start an audit with `audit.py start`.** It runs `diff_inventory.py`, `inventory.py`, `check_versions.py`, `count_usage.py` and `count_mcp_usage.py`, stores their full outputs in `<data>/reports/` and prints one line per tool. Exit code 1 means a tool failed: read its output file. Read the output files instead of running the tools again. From `versions.txt` give the version agent only desktop plugins, claude.ai skills and the plugins reported as "unknown".
    Enter the calls as `usage_count` and the line PERIOD as `usage_period` by the counting rule in `docs/review-guide.md` (phase 2): 0 only if the assignment is sure, otherwise leave the key out.
11. **MCP cost only from the user's pasted `/context` output.** Never run `/context` yourself. Ask the user to run it in a new Claude Code session, expand "MCP tools" and paste the text or a file, then run `mcp_cost.py`. Permanent = loaded MCP tools + server instructions; deferred only on demand; per-server totals cannot be split. Connector IDs (UUIDs) are resolved to names from the desktop app's local session files; `--no-resolve` skips this.
12. **After an audit** (numbers final, check passed) run `history.py snapshot`.
13. **Write decisions down immediately** (rule 4), status and open items in `<data>/notes.md`, not only in the chat. Present a customization listed there again only if something changed (new version, new finding, different usage).
14. **This plugin is updated only with `claude plugin update customization-audit@customization-audit`,** and only on the user's request.
15. **The overview as a private artifact: only after a question and a yes.** The local data stays the only source; the artifact is a copy of it. The section below is binding.

## The overview as a private artifact (optional)

This needs a tool in the running session that publishes an HTML file as a private artifact on claude.ai (its name differs between environments). **Without such a tool do not ask and do not mention it;** only if the user asks for it, say that this session has no tool for it.

**When to ask,** at most once per session (questions that steps 5 and 6 below require do not count):

- In an audit: directly after `history.py snapshot` and after `check_overview.py` has passed again. The snapshot is the end of the audit; without one (postponed or stopped) there is no question.
- In `audit-decide`: after the decisions from the user's message are recorded, and only if `<data>/notes.md` already holds an artifact link.

Ask whether the overview should also be published (or updated) as a private artifact. Without a yes nothing is published. A yes counts for this one time.

**If the user asks for it on their own,** at any time and also a second time in the session, no audit or snapshot is needed and the request is the yes. Before the first time still show the notice below and wait for the confirmation.

**Before the first time** (no link in the notes) show this notice together with the question, translated into the user's language:

> The whole page is then on claude.ai with all the data it shows: your customizations (also removed ones), candidates, organizations, usage, token values, history, recommendations, security notes, open items and your own notes. The artifact is private at first; it can only be shared on claude.ai, by you. Deleting it there leaves the local page untouched. The link to `reports/` leads nowhere in the artifact, because the reports stay on your computer.

**How:**

1. Sample data is never published. If `sample_data.py status` reports sample data, do not ask; if the user asks for it, decline and say why.
2. Publish `<data>/audit-overview.html` unchanged and completely; it shows all your data. Never publish `<data>/audit-data.json`. Do not shorten it and do not write a page of your own.
3. The link stands in `<data>/notes.md`, section "Status and open items", as exactly one line `Artifact: <link>`. Add it after the first time.
4. If the line is there, update that artifact and do not create a second one: read its current state first (version, who can see it), then publish the new version to the same link.
5. If the artifact is shared, or the tool does not tell who can see it, say so before the update, and update only after a yes that was given knowing this.
6. If it was deleted or cannot be reached, say which of the two the tool reports and ask whether a new one should be created. After a yes, publish a new one and replace the line; after a no, leave everything as it is. The notice is not needed again.
7. Never share, unshare or delete the artifact yourself. The user does that on claude.ai.
8. If publishing fails, say so. The audit is complete all the same.

Everything in `<data>` describes the user's personal setup. Never put it into a public repository.
