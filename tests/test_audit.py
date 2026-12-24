"""Tests for tools/audit.py with a fake home. Run: python3 -I tests/test_audit.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()
FILES = {"diff.txt", "inventory.tsv", "inventory.txt", "versions.txt", "usage.txt", "mcp_usage.txt"}
SESSION = "11111111-2222-3333-4444-555555555555"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


home = W / "home"
plug = home / ".claude" / "plugins" / "cache" / "demo"
write(plug / ".claude-plugin" / "plugin.json", json.dumps({"name": "demo", "version": "1.0.0"}))
write(plug / "skills" / "one" / "SKILL.md", "---\nname: one\ndescription: does one thing\n---\n")
market = home / ".claude" / "plugins" / "marketplaces" / "shop"
write(market / ".claude-plugin" / "marketplace.json",
      json.dumps({"name": "shop", "plugins": [{"name": "demo", "source": "./demo", "version": "2.0.0"}]}))
write(market / "demo" / ".claude-plugin" / "plugin.json", json.dumps({"name": "demo", "version": "2.0.0"}))
write(home / ".claude" / "plugins" / "known_marketplaces.json", json.dumps({"shop": {"installLocation": str(market)}}))
write(home / ".claude" / "plugins" / "installed_plugins.json",
      json.dumps({"plugins": {"demo@shop": [{"installPath": str(plug), "version": "1.0.0"}]}}))
write(home / ".claude" / "settings.json", json.dumps({"enabledPlugins": {"demo@shop": True}}))
write(home / ".claude" / "skills" / "mine" / "SKILL.md", "---\nname: mine\ndescription: my skill\n---\n")
write(home / ".claude" / "projects" / "p" / (SESSION + ".jsonl"), json.dumps(
    {"type": "assistant", "timestamp": "2026-02-03T10:00:00Z", "sessionId": SESSION, "message": {"content": [
        {"type": "tool_use", "id": "t1", "name": "mcp__docs__search", "input": {}}]}}) + "\n")


def run(page, *args, tools=ROOT / "tools"):
    env = dict(os.environ, CUSTOMIZATION_AUDIT_HOME=str(home))
    p = subprocess.run([sys.executable, "-I", "-B", str(tools / "audit.py"), "start", "--page", str(page)] + list(args),
                       env=env, capture_output=True, text=True, encoding="utf-8", cwd=str(W))
    return p.returncode, p.stdout + p.stderr


def names(folder):
    return {p.name for p in folder.iterdir()}


# ---- everything works; the page stays as it is
data = W / "data folder"
data.mkdir()
page = data / "audit-overview.html"
shutil.copyfile(ROOT / "audit-overview.html", page)
write(W / "empty.json", "{}")
subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "import_data.py"), str(W / "empty.json"), "--replace", str(page)],
               check=True, capture_output=True)
before = page.read_bytes()
rc, out = run(page, "--session", SESSION)
assert rc == 0, out
assert names(data / "reports") == FILES and page.read_bytes() == before
lines = {ln.split()[0]: ln for ln in out.splitlines() if ln.startswith("  ")}
assert "2 change(s)" in lines["Changes"] and "Local plugins 1, Own skills 1" in lines["Changes"], out
assert "2 entries (local-plugin 1, own-skill 1)" in lines["Inventory"] and "inventory.tsv" in lines["Inventory"], out
assert "1 plugin(s) with a newer version, 0 unknown, 1 checked" in lines["Versions"], out
assert "2026-02-03 to 2026-02-03" in lines["Usage"] and "usage.txt" in lines["Usage"], out
assert "1 MCP server(s)" in out and "All 5 tools ran" in out, out
tsv = (data / "reports" / "inventory.tsv").read_text(encoding="utf-8")
assert tsv.startswith("source\t") and "approx." not in tsv and len(tsv.splitlines()) == 3
assert "approx." in (data / "reports" / "inventory.txt").read_text(encoding="utf-8")
assert "--- notes and errors ---" in (data / "reports" / "usage.txt").read_text(encoding="utf-8")  # no history.jsonl
row = [x for x in (data / "reports" / "mcp_usage.txt").read_text(encoding="utf-8").splitlines() if x.startswith("docs\t")]
assert row and row[0].split("\t")[4] == "1", row  # the session id was passed on

# ---- the TSV cannot be written: failure, although inventory.py itself ends with 0
(data / "reports" / "inventory.tsv").unlink()
(data / "reports" / "inventory.tsv").mkdir()
rc, out = run(page)
assert rc == 1 and "inventory.py (inventory.tsv was not written)" in out and "1 of 5 tools failed" in out, out
(data / "reports" / "inventory.tsv").rmdir()

# ---- an old TSV that is not rewritten counts as a failure too
if os.name == "posix" and os.geteuid() != 0:
    old = data / "reports" / "inventory.tsv"
    old.write_text(tsv, encoding="utf-8")
    old.chmod(0o444)
    rc, out = run(page)
    assert rc == 1 and "inventory.tsv was not written" in out and old.read_text(encoding="utf-8") == tsv, out
    old.chmod(0o644)

# ---- one tool fails, the others still run (copy of the tools with a broken one)
tools = W / "tools"
shutil.copytree(ROOT / "tools", tools, ignore=shutil.ignore_patterns("__pycache__"))
(tools / "check_versions.py").write_text("import sys\nprint('half')\nsys.exit('broken on purpose')\n", encoding="utf-8")
rc, out = run(page, tools=tools)
assert rc == 1 and "FAILED: check_versions.py (exit code 1) broken on purpose" in out, out
assert "MCP server(s)" in out and "1 of 5 tools failed: check_versions.py" in out, out
assert "broken on purpose" in (data / "reports" / "versions.txt").read_text(encoding="utf-8")

# ---- diff_inventory.py: exit 1 means changes, exit 2 is a failure
page.write_text("no page", encoding="utf-8")
rc, out = run(page)
assert rc == 1 and "FAILED: diff_inventory.py (exit code 2)" in out, out
assert run(data / "missing.html")[0] == 1

print("test_audit: OK")
