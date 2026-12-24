"""Updates real old copies of the project to a new state with their OWN update.py. Run before a release:

    python3 -I tests/transition.py [<commit or tree, default HEAD>]

Needs a git checkout with the tags below, so its name does not match test_*.py. For every tag, once without and
once with an existing data folder of the plugin: unpack the tag, load sample data, write own text into the USER
sections, `update.py apply <zip of the new state> --yes`, compare, then go back with the command that the new
update.py prints (`backup.py restore`), compare, and move the updated copy into the plugin. Everything happens
in throw-away copies with a fake home (CUSTOMIZATION_AUDIT_HOME); only there is --yes allowed. No network."""
import concurrent.futures
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
sys.path.insert(0, str(ROOT / "tools"))
import setup_data as sud  # noqa: E402

TAGS = ["v1.4.0", "v1.4.3", "93d8e60", "v1.8.0"]  # 93d8e60 is 1.5.0, which has no tag
REF = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
SD = sud.load_modules(ROOT / "tools")
MINE = {"decisions": "| my-plugin | keep, used daily | 2026-10-01 |", "status": "My own status text with an umlaut: Prüfung."}


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT)] + list(args), check=True, capture_output=True).stdout


def snap(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in Path(folder).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts}


def blocks(root):
    """The data of a copy (in the page) or of a data folder (in audit-data.json)."""
    return sud.strip_version(sud.read_data(SD, root / "audit-overview.html"))


def one(work, tag, zip_path, version, with_data):
    name = "%s, %s data folder" % (tag, "with" if with_data else "without")
    base = work / (tag + ("-data" if with_data else ""))
    root, home = base / "copy", base / "home"
    root.mkdir(parents=True)
    home.mkdir()
    env = dict(os.environ, CUSTOMIZATION_AUDIT_HOME=str(home))

    def tool(script, *args, where=root):
        p = subprocess.run([sys.executable, "-I", "-B", str(where / "tools" / script)] + [str(a) for a in args],
                           env=env, cwd=str(root), capture_output=True, text=True, stdin=subprocess.DEVNULL)
        assert p.returncode == 0, "%s: %s %s\n%s" % (name, script, args, p.stdout + p.stderr)
        return p.stdout

    with tarfile.open(fileobj=io.BytesIO(git("archive", tag))) as t:
        t.extractall(root)
    tool("sample_data.py", "load")
    rules = sud.rd(root / "CLAUDE.md")
    for text, own in (("| | | |", MINE["decisions"]), ("Status: not started.", MINE["status"])):
        assert rules.count(text) == 1, (name, text)
        rules = rules.replace(text, own)
    (root / "CLAUDE.md").write_text(rules, encoding="utf-8")
    (root / "reports" / "audit-report.md").write_text("my report\n", encoding="utf-8")
    (root / "mine.txt").write_text("my file\n", encoding="utf-8")
    data = home / ".claude" / "customization-audit"
    if with_data:
        tool("setup_data.py", where=ROOT)
        (data / "notes.md").write_text("my notes\n", encoding="utf-8")
    before, before_data = snap(root), snap(data)
    old_blocks, old_sections = blocks(root), sud.extract_user_sections(rules)[0]

    tool("update.py", "apply", zip_path, "--yes")
    after = snap(root)
    assert after["VERSION"].decode().strip() == version, name
    assert blocks(root) == old_blocks and old_blocks["plugins"], name
    assert ('<span class="count version">%s</span>' % version).encode() in after["audit-overview.html"], name
    sections = sud.extract_user_sections(sud.rd(root / "CLAUDE.md"))[0]
    assert sections == old_sections and all(MINE[n] in sections[n] for n in MINE), name
    assert after["reports/audit-report.md"] == b"my report\n" and after["mine.txt"] == b"my file\n", name
    assert snap(data) == before_data and data.exists() == with_data, name
    tool("check_overview.py")
    out = subprocess.run([sys.executable, "-I", "-B", str(root / "tests" / "test_plugin.py")], capture_output=True, text=True)
    assert out.returncode == 0 and ("skipped" in out.stdout) == tag.startswith("v1.4"), (name, out.stdout + out.stderr)

    # move the updated copy into a data folder of its own
    home2 = base / "home2"
    home2.mkdir()
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / "setup_data.py"), "--from", str(root)],
                       env=dict(env, CUSTOMIZATION_AUDIT_HOME=str(home2)), capture_output=True, text=True)
    moved = home2 / ".claude" / "customization-audit"
    assert p.returncode == 0, (name, p.stdout + p.stderr)
    assert not (root / "audit-data.json").exists() and (moved / "audit-data.json").is_file(), name
    assert sud.read_blocks(SD, sud.rd(moved / "audit-overview.html"), moved) == SD.EMPTY, name
    assert blocks(moved) == old_blocks and all(t in sud.rd(moved / "notes.md") for t in MINE.values()), name
    assert (moved / "reports" / "audit-report.md").read_text() == "my report\n" and snap(root) == after, name

    # the way back: update.py names the backup and the command; files added by the update stay
    out = tool("update.py", "rollback", "--yes")
    assert snap(root) == after, name
    m = re.search(r"python3 -I tools/backup\.py restore (\S+)\n", out)
    assert m and str(home / ".claude" / "backups" / m.group(1)) in out, (name, out)
    tool("backup.py", "restore", m.group(1), "--yes")
    back = snap(root)
    assert {k: back.get(k) for k in before} == before and snap(data) == before_data, name
    assert set(back) - set(before) == set(after) - set(before), name
    return name


def main():
    if len(sys.argv) < 2 and git("status", "--porcelain").strip():
        sys.exit("transition: uncommitted changes; commit them first or name a commit or tree")
    version = git("show", REF + ":VERSION").decode().strip()
    with tempfile.TemporaryDirectory(prefix="audit-transition-") as tmp:
        work = Path(tmp).resolve()
        zip_path = work / "release.zip"
        zip_path.write_bytes(git("archive", "--format=zip", "--prefix=release-%s/" % version, REF))
        jobs = [(tag, d) for tag in TAGS for d in (False, True)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for name in pool.map(lambda j: one(work, j[0], zip_path, version, j[1]), jobs):
                print("OK  %s -> %s and back" % (name, version))
    print("transition: OK")


if __name__ == "__main__":
    main()
