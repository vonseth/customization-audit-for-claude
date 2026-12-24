"""Tests for tools/check_overview.py: every built-in mistake must be found by its own check.
Run: python3 -I tests/test_check_overview.py   (temporary copies; the real page is only read)"""
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.abspath(__file__))).parent
TMP = tempfile.TemporaryDirectory()
W = Path(TMP.name).resolve()


def tool(script, *args):
    p = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "tools" / script)] + [str(a) for a in args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


def failed(out):
    return [int(n) for n in re.findall(r"^FAIL +(\d+) ", out, re.M)]


# the sample page, whatever data the real page holds
(W / "good").mkdir()
good = W / "good" / "audit-overview.html"
shutil.copyfile(ROOT / "audit-overview.html", good)
(W / "good" / "reports").mkdir()
(W / "empty.json").write_text("{}", encoding="utf-8")
assert tool("import_data.py", W / "empty.json", "--replace", good)[0] == 0
assert tool("sample_data.py", "load", good)[0] == 0
rc, out = tool("check_overview.py", good, "--strict")
assert rc == 0 and not failed(out) and "PASS  4  key figures" in out, out
HTML = good.read_bytes().decode("utf-8")


def swap(old, new):
    assert old in HTML, old
    return HTML.replace(old, new, 1)


def wrong_number():
    start = HTML.index("<!-- AUTO:KPIS:START -->")
    m = re.compile(r'(<div class="card"><b>)(\d+)').search(HTML, start)
    return HTML[:m.start(2)] + str(int(m.group(2)) + 1) + HTML[m.end(2):]


CASES = {
    4: ("wrong key figure", wrong_number()),
    7: ("external resource", swap("</footer>", '<img alt="" src="https://example.org/x.png"></footer>')),
    8: ("German text missing", swap('<span lang="en">Help</span><span lang="de">Hilfe</span>', '<span lang="en">Help</span>')),
    9: ("jump target missing", swap('<a href="#overlaps">', '<a href="#nowhere">')),
}


def case(number):
    what, html = CASES[number]
    d = W / str(number)
    (d / "reports").mkdir(parents=True)
    (d / "audit-overview.html").write_bytes(html.encode("utf-8"))
    rc, out = tool("check_overview.py", d / "audit-overview.html")
    assert rc == 1 and number in failed(out), (what, out)


def inventory():
    head = "source\torganization\tname\tstatus\n"
    tsv = W / "inventory.tsv"
    tsv.write_text(head + "local-plugin\t\tfrontend-design\tactive\n", encoding="utf-8")
    rc, out = tool("check_overview.py", good, "--strict", "--inventory", tsv)
    assert rc == 0 and "WARN 14" in out, out  # on the page, but not in this short inventory: a warning only
    more = W / "more.tsv"
    more.write_text(head + "local-plugin\t\tnot-on-the-page\tactive\n", encoding="utf-8")
    rc, out = tool("check_overview.py", good, "--strict", "--inventory", more)
    assert rc == 1 and failed(out) == [14] and "in the inventory but not on the page: not-on-the-page" in out, out


with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for job in [pool.submit(case, n) for n in CASES] + [pool.submit(inventory)]:
        job.result()
print("test_check_overview: OK")
