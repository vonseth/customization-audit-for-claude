# Review guide

How an audit works, so you can repeat it every few months in the same scope and the same form. To start one, type `/customization-audit:audit` (plugin). In a ZIP copy tell Claude: "Run the audit following docs/review-guide.md."

**Paths in this guide** are written for a ZIP copy, where everything lies in one folder. With the plugin the mapping in [skills/audit/rules.md](../skills/audit/rules.md) applies: the tools lie in the plugin folder; the page, `reports/` and `notes.md` (your decisions and status, in a ZIP copy in `CLAUDE.md`) lie in the data folder `~/.claude/customization-audit/`, and every tool gets the absolute path of the page. There only the data blocks of the page are changed; everything else on it is replaced by `tools/setup_data.py` at the next call, with a backup.

## Purpose

1. **Security:** Is any installed skill, plugin or MCP server harmful or risky (hooks, network access, executed third-party code, data leaving your computer, prompt injection)?
2. **Usefulness:** Which customizations give you no benefit for what you actually do?
3. **Ballast:** How much permanent context does each one occupy in every session (token cost), and where do they overlap?
4. **Usage:** What do you actually call, and how often?
5. **Currency:** Are there newer versions? If yes, check what changed and point it out. Updating happens only after your approval.
6. **Result:** A complete list with a recommendation per item, then a one-by-one discussion, then changes only with your consent.

## Principles (binding)

- **Read-only first.** Everything in the review phases only reads.
- **Nothing changes without your explicit consent.** First the complete list, then the one-by-one discussion, then the change.
- **Back up before every change** with `tools/backup.py create` to `~/.claude/backups/<reason>-<date>/`, and check the result after every change. Restoring (`backup.py restore`) asks for the user's confirmation.
- **Measure, don't guess.** Count or measure numbers. Permanent context in tokens is roughly the number of characters divided by 3.7. Anything that is not measured is marked as an estimate.
- **Smallest fitting model for sub-agents:** a small model for mechanical work (counting, pattern search, collecting), a mid-size model for judgement (security, overlaps, wording). Run independent agents in parallel.
- **Independent quality gate** at the end: a separate agent checks the report against the raw data.
- **One explanation per item**, in the fixed structure of [explanation-template.md](explanation-template.md), and wait for your answer.
- **Document continuously:** every decision goes into the files right away (data block, report, `notes.md` or `CLAUDE.md`).

## Where customizations live

| Source | Where | Removed by |
|---|---|---|
| Local Claude Code plugins | `~/.claude/plugins/installed_plugins.json`, cache in `~/.claude/plugins/cache/`, enabled state in `~/.claude/settings.json` (`enabledPlugins`) | Claude, with the `claude plugin` command |
| Your own skills and agents | `~/.claude/skills/`, `~/.claude/agents/` | Claude (after a backup) |
| Desktop-app plugins | Desktop-app data folder, in `local-agent-mode-sessions/<user>/<organization>/rpm/manifest.json` and `plugin_*` folders | **You**, in the Claude app (Customize, then Plugins) |
| claude.ai skills | Desktop-app data folder, in `local-agent-mode-sessions/skills-plugin/...` | **You**, in the Claude app (Customize, then Skills) |
| MCP servers | Plugin `.mcp.json` files, `~/.claude.json` (`mcpServers`), `claude_desktop_config.json`, desktop extensions; claude.ai connectors live in your account, not on disk | Depends on the kind (see pitfalls) |
| Built-in plugins of Claude Code | Listed in `~/.claude.json` under `pluginUsage` with the id `@builtin` | Part of the app, not yours; list them, do not count them |

The desktop-app data folder:

| System | Folder |
|---|---|
| macOS | `~/Library/Application Support/Claude` (tested) |
| Windows | `%APPDATA%\Claude`, or for the installer downloaded from Anthropic `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude` (untested; locations from <https://code.claude.com/docs/en/hipaa-setup#code-tab-data>) |
| Linux | Not scanned (no official source found) |

`~/.claude/` has the same layout on all systems. If you use several organizations or accounts in the desktop app, plugins and claude.ai skills are separate per organization.

## Phases

### Phase 1: Changes since the last audit and inventory (Claude, a few minutes)

ZIP copy only (the plugin is updated with `claude plugin update`): optionally, before an audit, ask whether a newer version of this project exists: `python3 -I tools/update.py check` (read-only; the only tool that uses the network). Apply an update only on your request (`update.py apply`, with its own confirmation and backup); never in the middle of an audit.

Start with one command (Claude adds `--session <id>` with the id of the running session if it is known):

```text
python3 -I tools/audit.py start
```

It runs five tools one after the other, prints one line per tool and stores the full outputs in `reports/`: `diff.txt`, `inventory.tsv` and `inventory.txt`, `versions.txt`, `usage.txt`, `mcp_usage.txt`. If one tool fails, the others still run and the exit code is 1; the reason is in its output file. Each tool can also be started on its own.

**Changes (`diff.txt`, from `diff_inventory.py`).** The tool compares what is installed now with the page `audit-overview.html` and lists, per kind, what is **new**, what is **gone**, what changed its **status** and which **token estimates** differ (at least 20 percent and 50 tokens; `--threshold` changes the percentage). A token difference can simply come from a different way of measuring. On an empty page everything is reported as new.

**Inventory (`inventory.tsv`, from `inventory.py`).** Lists every source with the number of skills, description characters (about the permanent context), hooks and MCP servers. Tokens per session are the description characters divided by 3.7 (an approximation). Also check: broken symlinks under `~/.claude/skills/`, `settings.json` and `settings.local.json` (permissions, hooks), marketplaces in `known_marketplaces.json`.

For MCP servers and connectors, read the sources in the table above. claude.ai connectors are not on disk: their tools and instructions are visible only to the running session, so Claude writes them down from the session. The app tool `session_connectors_status` (if available) gives the binding state of all MCP servers of the session.

### Phase 2: Read-only sub-agents in parallel

| Agent | Model | Task | Result file |
|---|---|---|---|
| **A Security (third party)** | mid | Every third-party and own package, file by file: hooks, network, data access, `eval`/base64, destructive commands, prompt injection, aggressive triggers. Risk level per package with file:line, "proven" vs "assumption" | `reports/A_security.md` |
| **B Pattern scan (official plugins)** | small | Tabulate hooks and MCP servers of all plugins, grep scripts for network, exec and secret patterns, list outdated cache versions | `reports/B_pattern_scan.md` |
| **C Usage** | small | Reads `reports/usage.txt` and `reports/mcp_usage.txt` (written in phase 1) and assigns the counts to the customizations by the counting rule below: skill calls, slash commands, agent types, MCP servers. Names and numbers only, no contents | `reports/C_usage.md` |
| **D Redundancy and usefulness** | mid | Description length per plugin (ballast), overlaps, fit to your work, recommendation Keep / Disable / Remove | `reports/D_redundancy.md` |
| **L Versions** | small | Version check of desktop plugins, claude.ai skills and own skills, plus whatever `check_versions.py` reports as unknown (see below) | `reports/L_versions.md` |

Ready-to-use briefs are in [agent-briefs.md](agent-briefs.md). Where you also have MCP servers or newly installed desktop plugins, run the same kind of agents for them (inventory: small model; security and usefulness: mid model).

**Counting rule for `usage_count` (binding).** All counts come from `reports/usage.txt` (`count_usage.py`), because only this tool also reads the sessions of the desktop app. An entry gets 0 only if it can be assigned for sure and does not occur; otherwise leave the key out.

| Entry | Count |
|---|---|
| Plugin | Sum of the rows in SKILLS, SLASH and AGENTS with the plugin's name (without `@marketplace`) before the colon, plus the rows in MCP_SERVERS for its own MCP servers (`plugin_<plugin>_<server>`). If the sum is 0 and the plugin has hooks (column in `inventory.tsv`), leave the key out: hooks are not counted |
| Own skill | Rows in SKILLS and SLASH with exactly this name (without `/`) |
| claude.ai skill | The same, also with the prefix `anthropic-skills:` (`anthropic-skills:pdf` counts for `pdf`) |
| MCP server | Rows in MCP_SERVERS, compared without the prefix `claude_ai_`, without a part in brackets ("Linear (Connector)" is "Linear"), without punctuation and case; several rows of the same server are added up |

- The name of a plugin is the internal one from its manifest, not the display name; `inventory.py` shows both if they differ.
- Rows without a prefix also count for a plugin if they are named like a skill, command or agent in its folder and no other active customization has that name. If the name is ambiguous or the folder cannot be read, the plugin gets no key instead of 0.
- Same name on several active entries (two organizations, desktop and local, own and claude.ai skill): without calls each gets 0; with calls all of them stay without the key, because the calls cannot be split.
- An MCP server gets 0 only if every row in MCP_SERVERS is assigned to an entry of the page or to a tool of the app (such as `ccd_...`, `terminal`, `visualize`). If a row is left over, for example a connector ID without a name, servers without a match get no key.
- `usage_period` in `data-meta` holds the two dates of the line PERIOD.
- MCP cost never comes from here, only from the pasted `/context` output.

**MCP cost (you run one command).** The context cost of connected MCP servers is only visible in Claude Code's `/context`. **The user runs it; Claude never does.** Ask the user to open a new Claude Code session, run `/context`, expand "MCP tools", copy the text and pass it on (as a file or pasted). Then:

```text
python3 -I tools/mcp_cost.py <file> --write
```

(Put the file before `--write`.) Measured: **permanent** = loaded MCP tools + MCP server instructions; **deferred** = tools loaded only on demand, reported separately; per server the number of tools and the total tokens of all its tools. The per-server totals cannot be split into loaded and deferred. The result goes to `data-tokens.mcp` (MCP line of the token card) and to `context_tokens` of each matching MCP entry. Without `--write` the tool only prints.

**Version check.** `reports/versions.txt` from phase 1 holds the output of `check_versions.py` (`--json` gives machine-readable output). It covers **local plugins** offline: it compares the installed version or commit with the local marketplace copy that the app keeps (version field if there is one, else the latest commit that touched the plugin folder) and answers "up to date", "newer available" or "unknown" with the reason. It fetches nothing, so "latest" means latest in the local copy. **Agent L** (runs in parallel) covers what the tool cannot: desktop plugins, claude.ai skills, own skills, MCP servers, and local plugins reported as "unknown". Where versions come from:

| Kind | Installed | Newest |
|---|---|---|
| Local plugins | `installed_plugins.json` (version, `gitCommitSha`) | `check_versions.py` (local marketplace copy). For "unknown": `plugin.json` or last commit of the source repository, read with `gh api`; **not** `plugin marketplace update` (that changes your setup) |
| Desktop-app plugins | `version` in `rpm/manifest.json` or the plugin's `plugin.json` | Managed by the app; compare with the last audit report. For third-party plugins with a GitHub source also check their newest version |
| claude.ai skills | No version number; SHA-256 of each `SKILL.md` | Managed by Anthropic; a changed hash since the last audit means a new version |
| Own skills (`~/.claude/skills/`) | Commit recorded in an origin note you keep next to the skill | Last commit of the source repository |
| MCP servers | Own servers: installed version; extensions: `manifest.json` | Own servers: newest version in the package index (read only); claude.ai connectors run at the provider and have no version |

If a newer version exists, a mid-size agent reviews only the changes (changelog, commit comparison) like agent A: new hooks, network access, scripts, permissions, changed triggers, license change. The result goes into the same partial report. The version state is the baseline for the next audit.

### Phase 3: Consolidation (Claude)

One running report, `reports/audit-report.md` (no date in the file name). Each audit adds a section "Review of <date>" with this outline:

0. Summary (table of key figures)
1. Where the customizations live
2. Security assessment
3. Usefulness and redundancy (3a keep, 3b optional, 3c disable, 3d remove, 3e tidy up, 3f broken)
4. Suggested order, and 4a "Changes made"
5. Method and limits
6. MCP servers and connectors
7. New desktop plugins (if any)
8. New versions (table: customization, installed, new, what changes, check result, recommendation "update" / "wait" / "do not update")

Every new section gets the heading "Changes made" (for example `### 4a Changes made`), also when it is still empty, and it stays English in a German report: `tools/decide.py` adds its lines to the last section with these words in the heading.

Claude checks samples itself before claiming anything (does the path exist, is the binary missing).

### Phase 4: Independent quality gate (mid model, read-only)

A separate agent checks the report against the inventory, the partial reports and the original files: completeness (every active package has a recommendation), factual accuracy (at least ten samples), contradictions (especially a recommendation against the usage data), risk of the recommendations (would a removal break something in use?), over- or understatement of security levels, spelling. Verdict: passed / passed with corrections / failed, with numbered corrections. All corrections are worked in and noted in the report.

### Phase 5: One-by-one discussion

One package at a time using [explanation-template.md](explanation-template.md). Order: security findings first, then new versions (what changes, check result, recommendation), then the section "Clean-up candidates" of the page from top to bottom, then the biggest context items, then the rest. Wait for your decision after each explanation. Customizations you deliberately kept are listed in `notes.md` (ZIP copy: `CLAUDE.md`) and are shown again only if something changed (new version, new finding, different usage).

### Phase 6: Changes (only after approval)

- **Remove or disable a local plugin:** `claude plugin uninstall <name>@<marketplace>` or `claude plugin disable <name>@<marketplace>`; then check `installed_plugins.json` and `enabledPlugins`.
- **Desktop-app plugin or claude.ai skill:** you remove it in the app (Customize, then Plugins or Skills). Claude then checks with `python3 -I tools/check_desktop_plugin.py "<name>"`, which answers "Yes, it was removed." or "No, it was not removed."
- **Own files:** back up first with `python3 -I tools/backup.py create <reason> <path> ...` (goes to `~/.claude/backups/<reason>-<date>/`), then remove.
- **Update (only after your approval per item):** local plugin `claude plugin update <name>@<marketplace>`; desktop plugins and claude.ai skills are updated by the app; own skills are re-copied from the new commit with your own adjustments reapplied. Back up first, check the version afterwards.
- **Before each of these changes** run `python3 -I tools/backup.py create <reason> <what changes>`; check the result afterwards. To undo, `python3 -I tools/backup.py restore <folder-name>` shows what would be overwritten and asks the user for a confirmation. Old backup folders without `manifest.json` are restored by hand.
- **Effect:** changes apply from the **next session**. Test plugins in a new session.

### Phase 7: Documentation

After every decision, one command:

```text
python3 -I tools/decide.py <name> keep|remove|disable --reason "<reason>" [--reason-de "<reason>"]
```

It changes the row on the page, sets the "As of" date, builds and checks the page, adds a line to "Changes made" in `reports/audit-report.md` and updates the table "Decisions (kept deliberately)" in `notes.md` (ZIP copy: `CLAUDE.md`). If something does not fit, it writes nothing and says why. It changes only the documentation, never an installed customization: for `remove` and `disable` make the change first (phase 6), check it, then record it. Update the measured token values by hand.

Other changes (new entries, updates, corrections): edit the data block in `audit-overview.html` (see [overview-structure.md](overview-structure.md)), run `python3 -I tools/build_overview.py`, then `python3 -I tools/check_overview.py`, and add the line to the report. The status and open items are kept in `notes.md` (ZIP copy: `CLAUDE.md`).

Enter the counts as `usage_count` per entry (counting rule in phase 2) and the period as `usage_period` in `data-meta`; they feed the section "Clean-up candidates" and the snapshot.

When the numbers of the page are final, store the snapshot for the history: `python3 -I tools/history.py snapshot` (`--note TEXT` adds a remark, `--replace` overwrites a snapshot of the same date, `list` shows all). Two or more snapshots make the token card show a timeline. Each snapshot also keeps the tokens and calls of every entry.

Before you call an audit finished, run `python3 -I tools/check_overview.py --strict --inventory reports/inventory.tsv` (inventory written with `python3 -I tools/inventory.py reports/inventory.tsv`). If the inventory lists installed items that the page does not show yet, this check fails on purpose until every one of them is recorded. It reports outdated content (missing files, references to removed items, deviating values, too-long fields); update everything it reports. Texts maintained by hand (open items, group notes, documentation table, glossary) should then be read against the actual state by a mid-size agent.

**Optional: the overview as a private artifact.** Directly after `history.py snapshot` and after `check_overview.py` has passed again, Claude asks once whether the overview should also be published (or updated) as a private artifact on claude.ai. It asks only if the session has a tool for this; without a snapshot there is no question, without a yes nothing is published, and sample data is never published. The full rule, with the notice before the first time, is in [skills/audit/rules.md](../skills/audit/rules.md#the-overview-as-a-private-artifact-optional). The link is kept as the line `Artifact: <link>` under "Status and open items" in `notes.md` (ZIP copy: `CLAUDE.md`).

## Pitfalls worth knowing

- **Never uninstall Claude Code with Homebrew's `--zap`:** it deletes `~/.claude.json` (account, connectors).
- **Plugin is not connector.** A claude.ai connector is independent of a plugin with the same name; removing one does not touch the other. "Disconnect" in the connector list is not "uninstall" of a plugin.
- **Display names differ** from plugin names in the app. Match by looking at the manifest, not only at the label.
- Plugin skills and agents carry the plugin's prefix (`<plugin>:<skill>`).
- A skill with `disable-model-invocation: true` does not appear in the model's skill list, but its agents do.
- Claude Code stores session data per folder path under `~/.claude/projects/`; moving or renaming a folder means a new session folder.
- Clicking through the app can install a plugin by accident; check the plugin list after a removal.
- `tools/inventory.py` counts hooks by text search; hits in reference texts are false alarms.
- Some folders (for example `~/Downloads` on macOS) are protected from Claude by the system; do not plan to process exports there.
- Pasted test prompts after a slash command should be plain running text (no backticks or lists); the app may reject them otherwise.
