# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## 2.1.1 – 2026-12-25

### Fixed

- `import_data.py --export` with damaged data (a block of the wrong type) says so, names the command that shows the place, and writes nothing. It used to end in a traceback after writing the file.
- `/customization-audit:audit`: after loading the sample data, Claude is told that it is in `audit-data.json`; in a test it had called the file empty. `CLAUDE.md` (for development) is shorter.

## 2.1.0 – 2026-12-24

Your audit data is now in a file of its own, `audit-data.json`, next to the overview page. The page is only built from it. Until now the data was inside the page.

**You need to do nothing:** the next `/customization-audit:audit` (or `audit-decide`) moves the data out of your page, after a backup of the page (reason `before-setup`).

**Going back to 2.0.0:** its tools do not know the new file and show an empty page. Import the file once with the tools of 2.0.0: `python3 -I tools/import_data.py "<data folder>/audit-data.json" --replace "<data folder>/audit-overview.html"`. Or take the page from the backup `before-setup`; it has the state from the day of the move. When you update again, `setup_data.py` stops if the page and `audit-data.json` hold different data by then, and says how to choose.

### Changed

- All tools read and write `audit-data.json` if it exists, otherwise the data blocks in the page as before. Only `setup_data.py` creates the file. The format of the data stays the same (schema version 2).
- `setup_data.py` builds a missing or damaged page again from `audit-data.json`. It stops without changing anything if the page and the file hold different data.
- `setup_data.py --from` also checks `audit-data.json` for data of yours, and refuses a data folder of the plugin as the source.
- `import_data.py --export` refuses to write to a file named `audit-data.json`.
- `audit-status` reads the new file and says so if the page still holds data of its own.
- Private artifact: the page no longer contains the data blocks; it still shows all your data.

### Fixed

- Sample data: the usage is now also shown in German ("4 Aufrufe" instead of "4 calls").

## 2.0.0 – 2026-12-24

The project is now only a plugin. Copies of the project folder ("ZIP copies") are no longer updated.

**If you use such a copy:** install the plugin and call `/customization-audit:audit --from <folder of the copy>` once. This takes over the page data, your decisions and status and your reports from a copy of any version; the old folder is only read. If you use a git checkout, do not run `git pull` first: move the data from the folder as it is. A copy that updates itself to 2.0.0 keeps its data and its own `CLAUDE.md` sections.

### Changed

- `update.py` no longer updates anything and uses no network. Every call says how to move to the plugin; after an earlier update it also names the backup and the command to restore it. No tool of the project uses the network any more.
- `CLAUDE.md` holds only notes for developing the plugin. The rules of an audit are in `skills/audit/rules.md`, your decisions and status in `notes.md`.
- README, guides, manual and the help on the page describe only the plugin and the move from an older copy.
- Tests: `test_update.py` checks the new `update.py`; the tests of the data format are now in `test_setup_data.py`; `transition.py` checks the way back with `backup.py restore`.

### Removed

- `update.py check`, `apply`, `rollback` and `migrate`, and with them the environment variable `GITHUB_TOKEN`.

## 1.8.0 – 2026-12-24

### Added

- Optional: the overview as a private artifact on claude.ai. Claude asks once at the end of an audit (and after a decision if such a page already exists), only if the session has a tool for it, and publishes only after a yes. The link is kept in `notes.md`, so that updates go to the same page. The rule is in `skills/audit/rules.md`; no script changed.
- `audit-status` shows the link as "Published overview".

### Changed

- Statements on privacy and network: the scripts upload nothing; only on request does Claude upload the overview.

### Fixed

- `backup.py restore` on Windows with Python 3.12 or older: a manifest with a path without a drive (such as `/etc/hosts`) is refused, as with newer versions. Found by the first test run on Windows.

## 1.7.0 – 2026-12-24

### Added

- New section "Clean-up candidates" on the page: up to ten plugins and skills that are not discussed yet, ordered by context cost and counted calls, with the reason in each row. The sections after it move up by one number; the jump bar has six links.
- Data format 2, only optional additions: `usage_count` for plugins, claude.ai skills and MCP servers, `discussed` for claude.ai skills, `usage_period` in `data-meta`. Data in format 1 is read and stamped as before.
- `history.py snapshot` also stores tokens and calls per entry (`items`) and the counted period, so that later versions can show trends. Old snapshots stay valid and are not filled in afterwards.
- `check_overview.py`: check 16 for the new section and the section numbers.
- Counting rule for `usage_count` in the review guide, in the brief of agent C and in the rules of the plugin.

### Changed

- `count_usage.py` and `count_mcp_usage.py` show connectors by name instead of by ID when the local app data knows the name.
- `decide.py` marks claude.ai skills as discussed.

## 1.6.1 – 2026-12-24

### Added

- Tests for the four scripts that had none of their own: `test_build_overview.py`, `test_check_overview.py`, `test_inventory.py`, `test_sample_data.py`.
- `.github/workflows/tests.yml`: runs all tests and the self-test on macOS, Windows and Linux at every push and pull request (Python 3.9 and the newest version, read-only, no secrets).
- `.gitattributes`: text files are always checked out with LF line endings.

### Fixed

- The tools left `__pycache__` folders in `tools/` with every Python except Apple's; now none of them does. Checked with Python 3.9 and 3.12 on macOS.
- The test command in the README ended without an error when a test had failed.
- `test_backup.py` used a function that does not exist on Windows.

## 1.6.0 – 2026-12-24

Less manual work: an audit starts with one command, and a decision is recorded with one command.

### Added

- `audit.py start`: runs `diff_inventory.py`, `inventory.py`, `check_versions.py`, `count_usage.py` and `count_mcp_usage.py`, stores their full outputs in `reports/` next to the page and prints one line per tool. A failing tool does not stop the others.
- `decide.py <name> keep|remove|disable --reason <text>`: changes the row on the page, takes a removed entry out of its overlap topic, sets the "As of" date, builds and checks the page, adds a line to "Changes made" in the report and updates the table "Decisions (kept deliberately)". All or nothing. It only records and never changes an installed customization.
- Tests: `test_audit.py`, `test_decide.py`.

### Changed

- The skills, guides, manual and the help on the page name the two commands instead of the single steps. Agent C reads the stored usage counts instead of counting again.
- The report heading "Changes made" is fixed (also in German reports), because `decide.py` looks for it.
- `.gitignore`: the outputs of `audit.py start` and `/notes.md`.

## 1.5.0 – 2026-12-24

The project is now a plugin. ZIP copies still work and update to this version as before; version 2.0.0 will drop the ZIP way.

### Added

- **Plugin** `customization-audit` (marketplace of the same name in this repository) with three commands that work from any folder: `/customization-audit:audit`, `/customization-audit:audit-decide` and `/customization-audit:audit-status` (writes nothing). They start only by their slash command. The working rules load only when a command runs; `claude plugin details` projects about 120 tokens per session for the three descriptions.
- **Data folder** `~/.claude/customization-audit/` with the page, `notes.md` (decisions and status) and `reports/`. It is separate from the plugin and survives updates and an uninstall.
- `setup_data.py`: creates the data folder and brings its page to the installed version (built and checked in a temporary folder first, with a backup if something changes). `--from <folder>` takes over page data, decisions, status and reports from a copy of any version; the old folder is only read. `--where` prints the path.
- Tests: `test_setup_data.py`, `test_plugin.py`, and `tests/transition.py`, which updates real 1.4.0 and 1.4.3 copies (needs the git tags; run before a release).

### Changed

- `build_overview.py`, `check_overview.py`, `import_data.py`: `assets/` and `VERSION` are taken from the folder of the page or, if they are not there, from the folder that holds `tools/`.
- The page links to the files of the project in the GitHub repository, because they do not lie next to the page in the data folder; `reports/` stays relative. `check_overview.py` verifies this.
- `update.py`: also replaces `.claude-plugin/` and `skills/` if the ZIP has them. The functions that read older copies moved to `setup_data.py`.
- README, guides, manual and the help on the page describe the plugin first, then the move, then the ZIP copy.

## 1.4.3 – 2026-11-20

### Added

- The overview page shows the installed version after its title, in the same style and proportion as the count next to a group heading. `build_overview.py` reads it from the file `VERSION` next to the page (new marker `AUTO:VERSION`; optional, so pages from before 1.4.3 still build). Test: `test_build_version.py`.

### Changed

- `check_overview.py`: the idempotency check copies `VERSION` along with the page.

## 1.4.2 – 2026-11-20

Fixes from a full review of 1.4.1.

### Fixed

- `update.py apply`: an update whose new version adds a data block no longer fails with `KeyError` (the old page gets the empty block).
- `update.py`: a `CLAUDE.md` with Windows line endings (CRLF) keeps your sections between the USER markers.
- `update.py`: restore and rollback check the backup manifest (absolute paths, no "..", only this project folder) before writing; symlinks in the project folder are restored as links; a failed automatic restore names a by-hand command that works.
- `update.py migrate`: a current page is left byte-identical and reported as "Already current, nothing to migrate".
- `schema.py`: a negative, non-integer or newer `schema_version` gives a clear message instead of a traceback.
- `check_desktop_plugin.py` now also checks claude.ai skills (`skills-plugin` folder); before, it always answered "removed" for them. If a plugin list or plugin file cannot be read it answers "Unknown" (exit 1) instead of "removed"; without any desktop-app data it prints a note and no answer (exit 0, as before).
- `backup.py`: a dangling symlink no longer crashes `create`; symlinks are stored and restored as links and never followed. Backups of folders outside the home folder can now be restored, after an extra warning; system folders are refused.
- `count_usage.py`: slash commands are counted once (not again from the history file); command tags inside pasted text or tool results are not counted.
- `count_usage.py`, `count_mcp_usage.py`: timestamps with unusual fractional seconds no longer fail on Python 3.9.
- `import_data.py`: a missing `assets/` folder or broken input gives a clear error instead of a traceback; `--export` no longer overwrites an existing file without `--force` and never overwrites the page.
- `mcp_cost.py --write` on a page without token data says how to add it.
- `check_versions.py`, `update.py`: pre-release versions (for example `1.5.0-beta.1` and `-beta.2`) are ordered by semantic versioning; an empty marketplace location or a malformed commit ID counts as "unknown".
- Every tool: `-h`/`--help` prints the usage and exits 0 without doing anything else; errors go to stderr (usage errors exit 2; `check_versions.py` now exits 1, not 2, when `installed_plugins.json` cannot be read); output cannot crash on consoles with a limited character set.

### Changed

- `update.py rollback` lists the files created since the update that it will remove, before asking.
- German page texts: "Das" after the sample-data colon, "Einzigartigkeit" as column head, "Überschneidungen" instead of "Doppelungen", consistent du-form in the usage entries, request names `docs/review-guide.md`, "Momentaufnahme speichern", "Kein offizielles Produkt von Anthropic", one note that the documentation is in English.
- README and manual: accurate scope of `inventory.py`, `history` in the list of data blocks, one name for the version report (`L_versions.md`), glossary note, `tests/` and `.github/` in the folder overview, how to run the tests, what `--export` writes, "latest release" for the first move to 1.4.0, `profile.md` explained in agent brief D, a note that Claude may search the web during an audit, "14 checks, plus one with `--inventory`", a note that release ZIPs are not signed.
- The connector ID in `test_mcp_cost.py` is now a made-up one.

### Added

- Tests: `test_cli.py` (help of every tool), `test_check_desktop_plugin.py`, `test_count_usage.py`, `test_import_data.py`, and new cases in the existing tests.

## 1.4.1 – 2026-11-20

### Fixed

- `mcp_cost.py` now reads the Markdown tables that the command-line `/context` prints (`| MCP tools | 27.4k | 2.7% |`, `| mcp__server__tool | server | 3.1k |`).
- `mcp_cost.py`: text copied from the desktop app with every column on its own line ("MCP tools", then the number, then the percent) is joined back into one line and parsed.
- `mcp_cost.py --write`: the name before " (" (for example "Linear" for "Linear (Connector)") now counts only for one entry that is not removed, only if no entry matches the server exactly, and a connected entry wins over the others; otherwise the entries are listed and left unchanged. Symbols such as "®" are ignored when matching.
- Tests (`test_mcp_cost.py`, `test_history.py`, `test_diff_inventory.py`, `test_update.py`) no longer depend on the data on the real page: they empty their own copy first, so they also pass when the page is filled.

### Added

- `mcp_cost.py`: connector IDs (UUIDs, as in the CLI format) are turned into connector names from the connector lists in the desktop app's local session files (`claude-code-sessions`, read-only, newest first, at most 200 files; only ID and name are used). Prints "Connector IDs resolved from local app data: N"; `--no-resolve` skips it. Tests with a fake home.

### Changed

- Glossary on the page (English and German) now covers every term of the manual's glossary.
- One wording for the first-audit request everywhere: "Run the audit following docs/review-guide.md." (German page: „Führe das Audit nach der Prüfanleitung durch.“).
- Manual and README: notes on pasting `/context` text, name matching, connector IDs, privacy statement for `mcp_cost.py`, new FAQ 31.
- `test_update.py` checks the format of `VERSION` instead of a fixed number.

## 1.4.0 – 2026-11-20

### Added

- `tools/update.py`: self-update with `check` (installed and latest version, release notes), `apply [zip]` (preview, confirmation, full backup through `backup.py`, replace the managed files, carry over your data and your `CLAUDE.md` sections, build, check, self-test; automatic restore on failure), `rollback` (restore from the backup of the last update) and `migrate` (for git users after `git pull`). The name of the last backup is kept in `.update-state.json` (ignored by git).
- `VERSION` file with the installed version.
- `schema_version` in `data-meta` (`tools/schema.py`, internal) with migrations; data without it counts as schema 0 and is migrated on import, update and `migrate`; data from a newer schema is refused.
- `CLAUDE.md`: sections between `<!-- USER:START name -->` and `<!-- USER:END name -->` (decisions, status) are carried over unchanged by an update.
- Tests `tests/test_update.py`; `check_overview.py` check 13 now excludes the internal modules `paths.py` and `schema.py`.

### Changed

- `backup.py` reads its version from `VERSION`.
- Documentation: README (feature table, tool table, new section "Updating", privacy), manual (updating, network statement, FAQ, glossary), getting started, review guide, overview structure and the usage and documentation sections of the page. The manual step-by-step for moving to a newer download now points to `update.py`; export and import remain as backup and manual path.

### Notes

- `update.py check` and `apply` without a ZIP are the only network access in the project: read-only GET requests to api.github.com. Nothing is uploaded. A private repository needs the environment variable `GITHUB_TOKEN`.
- Extra files you added inside the managed folders (`tools/`, `tests/`, `assets/`, `docs/`, `examples/`) are removed by an update; they are listed in the preview and kept in the backup.
- Upgrade from 1.3.0 or older: copies of those versions have no `update.py`, so use the manual path once (export, import, copy `reports/` and your `CLAUDE.md` decisions by hand). From 1.4.0 on, `update.py` does it.
- Only text between the USER markers in `CLAUDE.md` is kept; text outside is replaced. Rollback also reverts reports and data created since the update (a safety backup is made first).
- Safety limits: downloads and unpacked ZIPs are capped at 200 MB (ZIPs at 10,000 members), redirects to non-https URLs are refused, and files that are symlinks are replaced, never written through.

## 1.3.0 – 2026-11-20

### Added

- `tools/diff_inventory.py`: shows what changed since the last audit (new, gone, status, token change above a threshold) by comparing the current inventory with the page. Read-only.
- `tools/check_versions.py`: offline version check of local plugins against the local marketplace copies (version field, else commits); reports "unknown" with a reason when it cannot tell. Read-only, no network.
- `tools/mcp_cost.py`: measures the context cost of MCP servers from the text the user copies out of `/context` (desktop app and CLI formats); `--write` stores it on the page. Claude never runs `/context` itself.
- `tools/history.py`: `snapshot` appends the key numbers of an audit to the page, `list` prints them.
- `tools/backup.py`: `create`, `list`, `show` and `restore` for backups in `~/.claude/backups/` with a `manifest.json` (checksums); restore asks for confirmation and makes a safety backup first. The only tool that writes outside the project folder.
- Data: block `data-history` (list of snapshots) and the optional keys `data-tokens.mcp` (`permanent`, `deferred`, `measured_on`) and `data-mcp[].context_tokens`.
- Overview page: "History" timeline in the token card (from two snapshots), one line with the measured MCP cost, row "Context size (all tools)" in the details of MCP servers; Usage section and documentation table list the new functions.
- `check_overview.py`: check 12 (history), 13 (every tool is documented in README.md or docs/manual.md), 14 (inventory comparison, optional) and 15 (MCP cost).
- Documentation: README (features, tool table, privacy exception), manual (token card, running an audit, history and backups, FAQ, glossary), getting started, review guide, overview structure, agent briefs, `CLAUDE.md` working rules.

### Changed

- Review guide and agent brief L: local plugins are checked with `check_versions.py`; agent L only covers desktop plugins and claude.ai skills (and what the tool reports as unknown).
- Backups before changes are made with `backup.py create`; the old `~/.claude/backups/<reason>-<date>/` folders without manifest still work but are restored by hand.
- `import_data.py`, `sample_data.py` and the export include the history block.
- Privacy statement: one exception to "writes only inside the project folder" (`backup.py`).

## 1.2.0 – 2026-11-20

### Added

- User manual `docs/manual.md`: what the audit is for, first start, reading the overview, running an audit, decisions, day-to-day care (including adding candidates that were never installed, export and import), security and privacy, FAQ and troubleshooting, glossary.
- README: feature list and a short step-by-step guide for export and import.
- Overview page, section Usage: entries for adding a candidate, saving data (export) and bringing data along (import); the manual in the documentation table.
- `check_overview.py --help`.

### Fixed

- Getting started and review guide described two check results inaccurately (missing-file warning, `--inventory` on a page without entries).

## 1.1.0 – 2026-11-20

### Added

- `tools/import_data.py`: imports audit data from a JSON file (same shape as `examples/sample-data.json`) into a fresh download, so an existing review does not have to be repeated; `--export` writes the current page data to such a file (backup, moving to a newer download). Validates on a temporary copy first, refuses to overwrite existing data without `--replace`, never changes the input file.
- Documentation: "Moving existing data in" in Getting started and Overview structure, one line in the README.

## 1.0.3 – 2026-11-20

### Changed

- Open items are light cards with an accent edge instead of full accent-colour blocks, so they no longer outshout the page and differ from the sample notice.
- Group links above the list are a "Jump to:" row of underlined links, clearly different from the filter buttons.
- Status tags show only the word, without the dot.
- Sample notice uses a colon instead of a dash; candidate kinds read "Skill (single skill)" instead of a middle-dot chain.
- Token card values are laid out on a grid (arrow centred without computed offsets); filter buttons no longer wrap; footer text measure 72 characters; key-figure cards set their own text colour.

### Fixed

- `check_overview.py` ignores the "Jump to:" label when it checks the group links.

## 1.0.2 – 2026-11-20

### Added

- `data-tokens.first_audit_estimated`: when true, the first-audit value is labelled "estimated" / "geschätzt", otherwise "measured" / "gemessen". The sample data uses it.

### Fixed

- Token card: label, number and note of both values now sit on the same lines, and the arrow is centred on the numbers.

## 1.0.1 – 2026-11-20

### Fixed

- Big numbers in the token card and the key-figure cards rendered at label size, and the overlap legend showed two color squares per item: three style rules also matched the language spans inside the numbers and labels. They now apply to direct children only.

## 1.0.0 – 2026-11-20

### Added

- Overview page `audit-overview.html`: one self-contained, bilingual (English/German) page with key figures, open items, token card, overlaps, a searchable and filterable list of all customizations in eight groups, documentation table, glossary and usage notes. Works offline and without JavaScript.
- Python tools (standard library only): `inventory.py`, `count_usage.py`, `count_mcp_usage.py`, `check_desktop_plugin.py` (all read-only), `build_overview.py` and `check_overview.py`, `selftest.py`, plus `paths.py` for shared path logic.
- Sample data (`examples/sample-data.json`) and `tools/sample_data.py` with `load`, `remove` and `status`.
- Documentation: `docs/getting-started.md`, `docs/review-guide.md`, `docs/explanation-template.md`, `docs/overview-structure.md`, `docs/agent-briefs.md`.
- `CLAUDE.md` with working rules and a first-run routine for Claude, `DESIGN.md` with the design basis of the page.
- Stylesheet and local fonts (Roboto Slab, Roboto, JetBrains Mono) in `assets/`, with their licenses.
- Platform support: macOS full and tested; Windows `~/.claude` scanned, desktop-app folder untested; Linux `~/.claude` only.
