# Customization Audit for Claude

A toolkit and working method to audit and tidy the customizations of your Claude setup: plugins, skills and MCP servers. It takes stock of what is installed, checks it for security risks, measures how much permanent context each item costs, finds overlaps and unused items, and checks for new versions. Claude does the work with you in your own session. Nothing is changed without your explicit yes, and a backup is made first.

**Unofficial: not affiliated with Anthropic.**

## Features

| Area | What it does |
|---|---|
| **Inventory** | Lists your plugins, skills, agents, MCP servers and connectors: local, in the desktop app (per organization) and on claude.ai. `inventory.py` reads what is on disk; Claude adds claude.ai connectors and other MCP servers from your session. |
| **Security review** | Checks hooks, network access, executed code and data flows of each customization, with a risk level and evidence. |
| **Token cost** | Measures how much permanent context your customizations take in every session, before and after the audit. |
| **Clean-up list** | Shows up to ten plugins and skills you have not discussed yet that cost much context and are used little. |
| **Overlaps** | Groups customizations that do the same job and rates each one: core, complement or replaceable. |
| **Usage** | Counts how often skills, commands, agents and MCP tools were actually used in your sessions. |
| **Version check** | Looks for newer versions of what you have installed and summarizes the changes; updates only on your request. Local plugins are checked offline by `check_versions.py`. |
| **One command to start, one per decision** | `audit.py start` runs all collecting tools and sums them up; `decide.py` records a decision on the page, in the report and in your notes in one go, or not at all. |
| **Changes since the last audit** | `diff_inventory.py` compares what is installed now with your overview page: new, gone, changed status, noticeably changed token cost. |
| **MCP cost** | `mcp_cost.py` turns the output of your own `/context` run into the measured context cost of MCP servers, shown on the token card and in each server's details. App text with one value per line works; claude.ai connector IDs from the CLI format are turned into names from the desktop app's local data (`--no-resolve` skips this). |
| **History** | `history.py` stores a snapshot of your key numbers after each audit; from two snapshots on the token card shows a timeline. |
| **Backup and restore** | `backup.py` copies what you are about to change to `~/.claude/backups/` with a manifest, and restores it after your confirmation. |
| **Guided decisions** | Claude explains one customization at a time in a fixed structure and asks before it changes anything; a backup comes first. |
| **Candidates** | Keeps a list of things you might install later, researched but not installed, until you decide. |
| **Overview page** | One self-contained HTML file (`audit-overview.html`) with status, tokens, overlaps and open items; offline, without JavaScript, also on a phone; English or German by browser language, with a DE \| EN toggle. On request also as a private artifact on claude.ai. |
| **Plugin** | Three commands that work from any folder: `/customization-audit:audit`, `/customization-audit:audit-decide`, `/customization-audit:audit-status`. They load only when you call them. Your data lies in its own folder and survives updates and an uninstall. |
| **Self-update (ZIP copy)** | `update.py` moves your copy to the newest release: preview, your confirmation, a full backup first; your data and your own `CLAUDE.md` sections are kept, and a failed update is restored automatically. |
| **Export and import** | Saves all audit data to one JSON file as a backup, or moves it into a fresh download by hand. |
| **Sample data** | Fictional entries to see a filled page before your first audit; removable with one command. |
| **Checks** | Scripts that rebuild the page from its data and verify it (counts, links, both languages, no external resources). |

## Installation

You need Python 3.9 or newer (`python3 --version`) and Claude Code. In a terminal:

```text
claude plugin marketplace add vonseth/customization-audit-for-claude
claude plugin install customization-audit@customization-audit
```

Start a new Claude Code session in any folder and type:

| Command | What it does |
|---|---|
| `/customization-audit:audit` | Creates your data folder on the first call, then runs the audit with you. You can add a single wish, for example `/customization-audit:audit what changed since the last audit?` |
| `/customization-audit:audit-decide <customization> <decision>` | Records a decision in the page, the report and your notes. |
| `/customization-audit:audit-status` | Shows how old the last audit is, what changed since then and what is open. Writes nothing. |

Your data is in `~/.claude/customization-audit/`: the page `audit-overview.html`, your decisions and status in `notes.md`, and `reports/`. It stays there when the plugin is updated or removed.

**Update:** `claude plugin marketplace update customization-audit`, then `claude plugin update customization-audit@customization-audit`. The next `/customization-audit:audit` brings your page to the new version (with a backup first).

**Uninstall:** `claude plugin uninstall customization-audit@customization-audit`. Delete the data folder yourself if you no longer need it.

## Moving from a ZIP copy to the plugin

Install the plugin, then call it once with the folder of your old copy:

```text
/customization-audit:audit --from ~/Documents/customization-audit-for-claude
```

This takes over the data of the page, your decisions and status from `CLAUDE.md` and the files in `reports/`, from a copy of any version. The old folder is only read; delete it yourself when you have checked the result. The move is refused if the data folder already holds data of yours.

The plugin replaces the ZIP copy: version 1.5.0 supports both, version 2.0.0 will drop the ZIP way.

## ZIP copy (until version 2.0.0)

1. Open <https://github.com/vonseth/customization-audit-for-claude/releases/latest>.
2. Download **Source code (zip)** and unzip it.

Or, if you know git: `git clone https://github.com/vonseth/customization-audit-for-claude.git`

### Quick start of a ZIP copy

1. Check that Python 3.9 or newer is installed (`python3 --version`).
2. Download and unzip the project (see above).
3. Open the folder in Claude Code (desktop app: Code tab, then choose the folder; command line: `cd` into the folder and run `claude`).
4. Tell Claude: "Start the customization audit." Claude first asks whether you want to see the sample overview or begin the first audit.
5. Open `audit-overview.html` in your browser. For your first real audit say: "Run the audit following docs/review-guide.md."

The full walkthrough, including troubleshooting, is in [docs/getting-started.md](docs/getting-started.md). Everything about using the project day to day is in the [user manual](docs/manual.md).

### Updating a ZIP copy

Copies of version 1.3.0 or older do not contain `update.py` yet. For the first move, download the latest release (1.4.0 or newer) and use the manual path (export in the old copy, import in the new one, then copy `reports/` and your `CLAUDE.md` decisions by hand). From 1.4.0 on, `update.py` does this for you.

To move your copy to a newer release, open a terminal in the project folder:

1. **Check** what is new: `python3 -I tools/update.py check`. It shows the installed and the latest version and the release notes.
2. **Apply** the update: `python3 -I tools/update.py apply`. You first see a preview (files replaced, added or removed; what is kept) and are asked to confirm. Then a full backup of the project folder is made, the files are replaced, your data is carried over (and migrated to the current data format if needed) and the page is rebuilt and checked. If anything fails, the backup is restored automatically.
3. **Without network:** download the release ZIP by hand and run `python3 -I tools/update.py apply <release.zip>`.
4. **Undo:** `python3 -I tools/update.py rollback` restores the state from before the last update (after a confirmation; the preview lists the files created since the update that will be removed). Rollback also reverts reports and data created since the update (a safety backup is made first).

**Security note:** `apply` installs and runs code from the downloaded release ZIP (it runs the new version's build, check and self-test). Only apply ZIPs from this project's GitHub releases; the ZIP is not signed.

What is kept: your reports in `reports/`, all data on the overview page, the sections of your `CLAUDE.md` between the `USER:START` and `USER:END` markers, and any extra files outside the managed folders. Only text between the USER markers in `CLAUDE.md` is kept; put your own additions there. Text outside the markers is replaced. Extra files you added inside `tools/`, `tests/`, `assets/`, `docs/` or `examples/` are removed by an update; they show up in the preview and are in the backup.

If you installed with git, run `git pull` and then `python3 -I tools/update.py migrate`; it only migrates the data format and adds the markers to `CLAUDE.md`. For a private repository set the environment variable `GITHUB_TOKEN`. Details and troubleshooting are in the [user manual](docs/manual.md#updating-to-a-new-version).

You can still use export and import as a backup or to move your data by hand: `python3 -I tools/import_data.py --export my-audit.json` in the old copy (it refuses to overwrite an existing file unless you add `--force`), `python3 -I tools/import_data.py my-audit.json` in the new one (add `--replace` if the page already holds data). The export file describes your personal setup. Keep it private; never commit it to a public repository.

## Platform support

| System | Support |
|---|---|
| macOS | Full and tested. |
| Windows | `~/.claude` (your user folder) is scanned. The desktop-app folder is taken from the official documentation but untested. The automatic tests run on Windows with invented data. |
| Linux | `~/.claude` only. Desktop-app data is not scanned. The automatic tests run on Linux with invented data. |

## Requirements

- Python 3.9 or newer (standard library only, nothing to install with pip).
- Claude Code, either in the Claude desktop app or as the command line tool.

## Privacy

The tools only read local files. The plugin writes your data to `~/.claude/customization-audit/`; in a ZIP copy everything stays inside the project folder. In both cases `backup.py` (also called by `setup_data.py` and `update.py`) writes backups to `~/.claude/backups/` and, when you restore a backup and confirm, to the original paths recorded in that backup. The only tool that uses the network is `update.py`, and only when you run `check` or `apply` without a ZIP file: it sends read-only GET requests to api.github.com for the latest release of this project and downloads that release; the scripts never upload anything. For a private repository the token in `GITHUB_TOKEN` is sent only to api.github.com. Reports and the overview page stay on your computer; only if you say yes does Claude also upload the overview as a [private artifact](docs/manual.md#the-overview-as-a-private-artifact) to claude.ai. What you share is up to you. The scripts do not use the network (except `update.py`). Claude itself runs in your own session as usual and, during an audit, may search the web for version notes and information about candidates; nothing from your setup is sent with these searches except terms such as plugin names.

## Folder overview

| Path | Content |
|---|---|
| `audit-overview.html` | The overview page (generated parts plus your data) |
| `.claude-plugin/`, `skills/` | The plugin: manifest, marketplace entry and the three commands with their rules |
| `CLAUDE.md` | Project memory for Claude in a ZIP copy: working rules and your own decisions (in the plugin: `skills/audit/rules.md` and `notes.md`) |
| `docs/manual.md` | User manual: reading the page, audits, decisions, candidates, updating, export and import, FAQ |
| `docs/getting-started.md` | Set up and run the first audit |
| `docs/review-guide.md` | The audit method |
| `docs/explanation-template.md` | Fixed structure of each explanation of a customization |
| `docs/overview-structure.md` | How the page is built, data blocks, rebuild and check |
| `docs/agent-briefs.md` | Reusable briefs for sub-agents |
| `tools/` | Python scripts, see the table below |
| `assets/` | Stylesheet and fonts of the overview page |
| `examples/` | Fictional sample data |
| `tests/` | Tests for the tools, see "Running the tests" below |
| `.github/` | GitHub settings (funding link, automatic test run); not part of the release ZIP |
| `reports/` | Your audit report and sub-agent reports (filled during your audits) |
| `DESIGN.md` | Design basis of the overview page |
| `VERSION` | Installed version of the project (read by `update.py` and `backup.py`) |
| `CHANGELOG.md` | Versions and changes |

## Tools

All scripts are in `tools/`, use only the Python standard library and are started like `python3 -I tools/<name>.py`. Claude runs them for you; `--help` or the first lines of each file explain the options. `paths.py` and `schema.py` are internal modules and not started directly.

| Tool | Writes | What it does |
|---|---|---|
| `audit.py` | `reports/` next to the page | `start` runs `diff_inventory.py`, `inventory.py`, `check_versions.py`, `count_usage.py` and `count_mcp_usage.py`, stores their outputs and prints one line per tool. |
| `decide.py` | the page, `reports/audit-report.md`, the decision table in `notes.md` (ZIP copy: `CLAUDE.md`) | Records one decision (`keep`, `remove`, `disable`) in all three places; restores everything if the page does not pass the check. Never changes an installed customization. |
| `inventory.py` | the TSV file you name (optional) | Lists local and desktop-app plugins, claude.ai skills, your own skills and agents, and the MCP servers that plugins ship, with description size and hooks. Connectors and other MCP servers are not on disk; Claude collects them from the session. |
| `check_desktop_plugin.py` | nothing | Checks whether a desktop plugin or claude.ai skill (skills-plugin folder) is still installed. Answers "Unknown" if a plugin list cannot be read. |
| `count_usage.py` | nothing | Counts skill, command (each once) and agent calls in your session transcripts (names and numbers only). |
| `count_mcp_usage.py` | nothing | Counts calls per MCP server in your session transcripts. |
| `diff_inventory.py` | nothing | Shows what changed since the last audit: new, gone, status, token change. |
| `check_versions.py` | nothing | Offline version check of local plugins against the local marketplace copies. |
| `mcp_cost.py` | the page, with `--write` | Reads the text of your own `/context` run and measures the context cost of MCP servers; reads connector names from the desktop app's session files (read-only). |
| `history.py` | the page | Appends a snapshot of your key numbers; `list` shows them. |
| `backup.py` | `~/.claude/backups/`; on restore the original paths | Backs up files before a change (symlinks are stored as links), lists backups, restores them after confirmation (backups of folders outside your home folder only after an extra warning and confirmation; system folders are refused). |
| `build_overview.py` | the page | Rebuilds the generated parts of `audit-overview.html` from its data. |
| `check_overview.py` | nothing | Verifies the page (15 checks, plus one more with `--inventory`), including the documentation of the tools. |
| `sample_data.py` | the page | Loads, removes or reports the fictional sample data. |
| `setup_data.py` | `~/.claude/customization-audit/`; backup through `backup.py` | Creates or refreshes the data folder of the plugin; `--from <folder>` takes over the data of an older copy, `--where` prints the path. |
| `import_data.py` | the page; with `--export` a JSON file you name | Imports audit data from a JSON file or exports it. `--export` refuses to overwrite an existing file unless you add `--force`. |
| `update.py` | project folder; backup through `backup.py` | ZIP copies only: updates to the newest release (`check`, `apply`, `rollback`, `migrate`); the only tool that uses the network. |
| `selftest.py` | temporary folder | Runs every tool against a fake home folder. |

### Running the tests

The tests are in `tests/`. Run each file on its own, or all of them and the self-test in one line:

```text
s=0; for f in tests/test_*.py tools/selftest.py; do python3 -I "$f" || s=1; done; (exit $s)
```

This line is for macOS and Linux. It runs all of them and ends with exit code 1 if one failed.

On GitHub the same tests run after every push on macOS, Windows and Linux, on Windows and Linux also with Python 3.9 (`.github/workflows/tests.yml`).

The tests and the self-test work in a temporary fake home folder and never touch your real `~/.claude`.

## Support

If this saved you time and you would like to say thanks, you can [support the project](https://paypal.me/vonseth). Entirely optional.

## Author

Created by vonseth.

## License

MIT, see [LICENSE](LICENSE). The fonts in `assets/fonts/` are under their own licenses (Roboto Slab: Apache License 2.0; Roboto and JetBrains Mono: SIL Open Font License 1.1; the license files are next to the fonts).
