# CLAUDE.md - Customization Audit for Claude

Unofficial plugin (not affiliated with Anthropic) to audit Claude customizations. Answer in the language the user writes in.

**Your own audit data in this folder?** Then it is an older copy, no longer updated. Install the plugin (README) and move the data with `/customization-audit:audit --from <this folder>` (only read).

The rest is for development. Audit rules: `skills/audit/rules.md`.

## Structure

- `.claude-plugin/`, `skills/`: the plugin. `tools/`: scripts. `docs/`: guides. `assets/`, `audit-overview.html`: page template with empty data blocks.
- User data lies in `~/.claude/customization-audit/` (`audit-data.json`; the page is built from it), never in this repo.
- Tools access the data only through `load_blocks`/`save_blocks` of `tools/sample_data.py`: `audit-data.json` if it is there, else the blocks in the page (the updater of older copies fills them, so they stay). Only `setup_data.py` creates it.
- Page: data model in `tools/build_overview.py`, design in `DESIGN.md`, texts in English and German.

## Rules

- Python 3.9+, standard library only, no network. Start tools with `python3 -I`.
- Try things out only with `CUSTOMIZATION_AUDIT_HOME` set to an empty folder. `--yes` of `backup.py restore` is for tests; never answer its question for the user.
- `tools/update.py` stays: the updater of older copies refuses a release without it. It also loads `sample_data.py` and `schema.py` of the new release: keep `BLOCKS`, `EMPTY`, `pattern`, `write_blocks`, `SCHEMA`; they must need nothing new from `paths.py`.
- New data format: raise `CURRENT` in `tools/schema.py` and add a migration.

## Before a release

1. Same version in `VERSION`, `.claude-plugin/plugin.json`, `CHANGELOG.md`; then `python3 -I tools/build_overview.py` and `check_overview.py`.
2. All `tests/test_*.py` and `tools/selftest.py`, then `python3 -I tests/transition.py` (needs the git tags).
3. `claude plugin validate .` (one warning, about this file).
