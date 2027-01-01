"""One command for the build pipeline: starts the real ShortsForge server, runs the voice mock against it, stops the server.

WHY: the GitHub workflow needs ONE command that exits non-zero when the microphone pipeline breaks (browser test in CI).
HOW: python tools/voice_mock/run_ci.py      (needs: pip install -r requirements-app.txt playwright espeakng-loader pocketsphinx
                                             and: playwright install --with-deps chromium; ffmpeg on PATH)
Exit code 0 = every check passed. The server's output is printed when something fails, so the log explains why.
TO IMPROVE: also run split_probe.py (editor divider drag) and add a screenshot upload on failure.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def main() -> int:
    work = tempfile.mkdtemp(prefix="sf_ci_")
    env = dict(os.environ, SHORTSFORGE_SAVE_DIR=os.path.join(work, "save"), HOME=work, USERPROFILE=work)
    log = open(os.path.join(work, "server.txt"), "w+", encoding="utf-8")
    srv = subprocess.Popen([sys.executable, "-m", "shortsforge.app.desktop", "--no-open", "--out", os.path.join(work, "out")],
                           cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        url = None
        for _ in range(90):                                   # wait up to ~45 s for "http://127.0.0.1:PORT/?t=TOKEN"
            time.sleep(0.5)
            log.flush(); log.seek(0)
            m = re.search(r"http://127\.0\.0\.1:\d+/\?t=\S+", log.read())
            if m:
                url = m.group(0)
                break
            if srv.poll() is not None:
                break
        if not url:
            print("The server did not start:\n" + Path(log.name).read_text(encoding="utf-8", errors="replace"))
            return 2
        print("server is up")
        code = subprocess.call([sys.executable, str(ROOT / "tools" / "voice_mock" / "voice_mock.py")],
                               cwd=ROOT, env=dict(os.environ, SF_URL=url))
        if code != 0:
            log.flush(); log.seek(0)
            print("---- server output ----\n" + log.read()[-3000:])
        return code
    finally:
        srv.terminate()
        try:
            srv.wait(10)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
