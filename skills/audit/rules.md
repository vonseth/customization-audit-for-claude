# Rules of the customization audit

`<plugin>` and `<data>` are the two folders named in the skill that sent you here.

## How to read paths in the guides

The guides in `<plugin>/docs/` are written for a copy of the project in one folder. Here the data is separate. This mapping is binding for every guide and brief:

| In a guide | Here |
|---|---|
| `tools/<name>.py` | `<plugin>/tools/<name>.py`, started as `python3 -I -B "<plugin>/tools/<name>.py"` (`-B`: no cache files in the plugin folder) |
| `docs/`, `examples/`, `assets/` | the folder of the same name in `<plugin>` |
| `reports/`, `<workdir>` | `<data>/reports/` |
| `audit-overview.html`, "the page" | `<data>/audit-overview.html` |
| decisions and status in `CLAUDE.md` | `<data>/notes.md` |
| `tools/update.py` | does not apply, see rule 14 |

**Always pass the absolute path of the page.** Without it the tools use the page inside the plugin. Put paths in quotes.

| Tool | Call |
|---|---|
| `diff_inventory.py` | `"<data>/audit-overview.html"` |
| `inventory.py` | `"<data>/reports/inventory.tsv"` |
| `build_overview.py`, `check_overview.py` | `"<data>/audit-overview.html"` |
| `history.py` | `snapshot "<data>/audit-overview.html"`, `list "<data>/audit-overview.html"` |
| `sample_data.py` | `load`, `remove` or `status`, then `"<data>/audit-overview.html"` |
| `import_data.py` | `<file.json> "<data>/audit-overview.html"`, `--export <file.json> "<data>/audit-overview.html"` |
| `mcp_cost.py` | `<file> --write "<data>/audit-overview.html"` |
| `count_usage.py`, `count_mcp_usage.py`, `check_versions.py`, `check_desktop_plugin.py`, `backup.py` | no page needed |

Sub-agents know neither folder nor mapping: write the absolute paths into every brief.

**On the page only the data blocks are yours to change** (`<script type="application/json" id="data-...">`). Everything else on it is replaced by `setup_data.py` at the next call, after a backup. If `setup_data.py` ends with exit code 1, show the message, correct the data only after the user agrees, and run it again.

## Working rules

1. **No change without explicit consent.** List first, explain, ask, then act.
2. **Explanations follow `docs/explanation-template.md`,** one package at a time, then wait for the answer.
3. **Sub-agents with the smallest fitting model** (small for mechanical work, mid-size for judgement), in parallel where independent; briefs in `docs/agent-briefs.md`. At the end an **independent quality gate** by a separate agent.
4. **After each decision** update the matching row in the data block of the page, then run `build_overview.py` and `check_overview.py`. Update the "As of" date and the measured token values by hand.
5. **Log each change** as a line in the section "Changes made" of `<data>/reports/audit-report.md`.
6. **Back up before every change:** run `backup.py create <reason> <paths>` first (goes to `~/.claude/backups/<reason>-<date>/` with a manifest); check the result after every change. `backup.py restore` asks the user for a confirmation: never pass `--yes` and never answer that question yourself. Old backup folders without a manifest are restored by hand.
7. **Measure, don't guess.** Count or measure numbers (tokens are about characters divided by 3.7); mark estimates as estimates.
8. **Keep the overview current.** Before an audit counts as finished, run `check_overview.py "<data>/audit-overview.html" --strict --inventory "<data>/reports/inventory.tsv"` (create the file first with `inventory.py`) and fix everything it reports.
9. **Desktop-app plugins and claude.ai skills** are removed by the user in the app; local plugins by Claude with the `claude plugin` command. Never uninstall Claude Code with Homebrew `--zap`.
10. **Start an audit with `diff_inventory.py`** (changes since the last audit; exit code 1 means changes were found). Check local plugin versions with `check_versions.py` (offline); give the version agent only desktop plugins, claude.ai skills and the plugins reported as "unknown".
11. **MCP cost only from the user's pasted `/context` output.** Never run `/context` yourself. Ask the user to run it in a new Claude Code session, expand "MCP tools" and paste the text or a file, then run `mcp_cost.py`. Permanent = loaded MCP tools + server instructions; deferred only on demand; per-server totals cannot be split. Connector IDs (UUIDs) are resolved to names from the desktop app's local session files; `--no-resolve` skips this.
12. **After an audit** (numbers final, check passed) run `history.py snapshot`.
13. **Write decisions down immediately** in `<data>/notes.md`, the report or the overview, not only in the chat. Present a customization listed there again only if something changed (new version, new finding, different usage).
14. **This plugin is updated only with `claude plugin update customization-audit@customization-audit`,** and only on the user's request. Never run `tools/update.py` here, also where a guide mentions it: it belongs to ZIP copies and would replace files inside the plugin folder.

Everything in `<data>` describes the user's personal setup. Never put it into a public repository.
