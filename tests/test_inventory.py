"""Tests for tools/inventory.py with a fake home. Run: python3 -I tests/test_inventory.py"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()
HEAD = ["source", "organization", "name", "status", "skills", "agents", "commands", "description_chars", "hooks", "mcp", "path"]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run(home, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "inventory.py")] + [str(a) for a in args],
                       env=dict(os.environ, CUSTOMIZATION_AUDIT_HOME=str(home)), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


def table(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == HEAD, lines[0]
    rows = [dict(zip(HEAD, ln.split("\t"))) for ln in lines[1:]]
    assert all(len(ln.split("\t")) == len(HEAD) for ln in lines), lines
    return {(r["source"], r["name"]): r for r in rows}


# ---- empty home: only the head line, exit 0
empty = W / "empty home"
empty.mkdir()
rc, out, err = run(empty, W / "empty.tsv")
assert rc == 0 and table(W / "empty.tsv") == {} and out.startswith("\t".join(HEAD)), (out, err)
assert not any(empty.iterdir())

# ---- a local plugin with everything, a disabled one, an own skill, an own agent
home = W / "home"
c = home / ".claude"
full = c / "plugins" / "cache" / "full"
write(full / ".claude-plugin" / "plugin.json", json.dumps({"name": "full"}))
write(full / "skills" / "one" / "SKILL.md", "---\nname: one\ndescription: 12345\n---\ntext\n")
write(full / "skills" / "two" / "SKILL.md", "---\nname: two\ndescription: 1234567\n---\n")
write(full / "agents" / "a.md", "---\nname: a\ndescription: 123\n---\n")
write(full / "commands" / "go.md", "---\ndescription: 1234\n---\n")
write(full / "hooks" / "hooks.json", json.dumps({"hooks": {"SessionStart": []}}))
write(full / ".mcp.json", json.dumps({"mcpServers": {"docs": {"command": "x"}}}))
off = c / "plugins" / "cache" / "off"
write(off / "skills" / "s" / "SKILL.md", "---\nname: s\ndescription: 12\n---\n")
write(c / "plugins" / "installed_plugins.json", json.dumps({"plugins": {
    "full@shop": [{"installPath": str(full)}], "off@shop": [{"installPath": str(off)}], "broken@shop": [{}]}}))
write(c / "settings.json", json.dumps({"enabledPlugins": {"full@shop": True, "off@shop": False}}))
write(c / "skills" / "mine" / "SKILL.md", "---\nname: mine\ndescription: 123456789\n---\n")
write(c / "agents" / "helper.md", "---\nname: helper\ndescription: 12345678\n---\n")
want = 4
try:
    os.symlink(str(W / "nowhere"), str(c / "skills" / "lost"))
    want = 5
except OSError as e:  # Windows without the right to create links
    print("skipped: broken symlink (%s)" % e)

rc, out, err = run(home, W / "full.tsv")
assert rc == 0, err
rows = table(W / "full.tsv")
assert len(rows) == want, rows
r = rows[("local-plugin", "full@shop")]
assert (r["status"], r["skills"], r["agents"], r["commands"], r["hooks"], r["mcp"], r["path"]) == (
    "active", "2", "1", "1", "True", "docs", str(full)), r
assert int(r["description_chars"]) >= 12, r
r = rows[("local-plugin", "off@shop")]
assert (r["status"], r["skills"], r["hooks"], r["mcp"]) == ("disabled", "1", "False", ""), r
r = rows[("own-skill", "mine")]
assert (r["status"], r["description_chars"]) == ("ok", "9"), r
assert rows[("own-agent", "helper.md")]["agents"] == "1"
if want == 5:
    r = rows[("own-skill", "lost")]
    assert r["status"].startswith("BROKEN") and r["skills"] == "0", r
assert "broken@shop has no installPath" in err
assert out.startswith((W / "full.tsv").read_text(encoding="utf-8").rstrip("\n")) and "approx." in out

print("test_inventory: OK")
