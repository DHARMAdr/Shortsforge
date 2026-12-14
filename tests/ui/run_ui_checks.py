"""
run_ui_checks.py - browser checks for the editor layout (needs: pip install playwright; playwright install chromium).

WHY: layout is pixels, so only a real browser can test it. NOT part of the normal pytest run.
HOW: python tests/ui/run_ui_checks.py [check_layout.py|check_interact.py]   (default: both)
     It starts the app from source on a free port with a throw-away save folder, then runs the check files.
HOW TO IMPROVE: run it in CI after installing Chromium.
"""
import re, subprocess, sys, tempfile, time, os, json
from pathlib import Path
from playwright.sync_api import sync_playwright   # the check files use this name

REPO = Path(__file__).resolve().parents[2]
tmp = Path(tempfile.mkdtemp())
env = dict(os.environ, HOME=str(tmp / "home"), SHORTSFORGE_SAVE_DIR=str(tmp / "save"))
log = tmp / "server.txt"
proc = subprocess.Popen([sys.executable, "-m", "shortsforge.app.desktop", "--no-open", "--out", str(tmp / "out")],
                        cwd=REPO, stdout=open(log, "w"), stderr=subprocess.STDOUT, env=env)
try:
    url = None
    for _ in range(80):
        time.sleep(.5)
        m = re.search(r"(http://127\.0\.0\.1:\d+/\?t=\S+)", log.read_text())
        if m:
            url = m.group(1); break
    assert url, "the app did not start: " + log.read_text()[-500:]
    for name in (sys.argv[1:] or ["check_layout.py", "check_interact.py"]):
        print("==", name)
        exec(compile((Path(__file__).parent / name).read_text(), name, "exec"))
finally:
    proc.terminate()
