"""Tests for the plugin files. Run: python3 -I tests/test_plugin.py
The version in .claude-plugin/plugin.json must be the one in VERSION; every skill starts only by its slash command."""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
if not (ROOT / ".claude-plugin").is_dir():
    print("test_plugin: skipped (no .claude-plugin/ folder: this copy was updated from a ZIP and is not the plugin)")
    sys.exit(0)

plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
assert plugin["version"] == version, "plugin.json %s, VERSION %s" % (plugin["version"], version)
assert [(p["name"], p["source"]) for p in market["plugins"]] == [(plugin["name"], "./")]
assert "version" not in market["plugins"][0], "the version stands only in plugin.json"

skills = sorted(p.name for p in (ROOT / "skills").iterdir() if p.is_dir())
assert skills == ["audit", "audit-decide", "audit-status"], skills
for s in skills:
    text = (ROOT / "skills" / s / "SKILL.md").read_text(encoding="utf-8")
    head = text.split("---\n")[1]
    assert "name: %s\n" % s in head and "disable-model-invocation: true\n" in head, s
for f in (ROOT / "skills").rglob("*.md"):   # every tool a skill names exists and is started from the plugin folder
    text = f.read_text(encoding="utf-8")
    for tool in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.(?:py|md))", text):
        assert (ROOT / tool).is_file(), "%s names %s" % (f, tool)
    assert "python3 -I tools/" not in text, f
rules = (ROOT / "skills" / "audit" / "rules.md").read_text(encoding="utf-8")
assert "${CLAUDE_PLUGIN_ROOT}" not in rules, "the variable is replaced only in SKILL.md"
status = (ROOT / "skills" / "audit-status" / "SKILL.md").read_text(encoding="utf-8")
calls = re.findall(r"tools/setup_data\.py\"([^`]*)`", status)
assert calls == [" --where"], calls
for f in (ROOT / "skills").rglob("*.md"):
    assert 'python3 -I "' not in f.read_text(encoding="utf-8"), "%s: use -I -B, no cache files in the plugin" % f
print("test_plugin: OK")
