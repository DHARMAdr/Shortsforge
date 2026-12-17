"""
test_v031.py - v0.31: companion skills (goals, reminders, memory search), security hardening, editor fixes.

WHY: these are new, so each one gets a test that fails if it breaks. Nothing here touches the clip algorithm.
HOW: small real objects and the real server on a free port (no video needed).
HOW TO IMPROVE: add a browser test (Playwright) that presses every editor shortcut; it was run by hand for v0.31.
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shortsforge.app import server, router, companion   # noqa: E402
from shortsforge.app.memory import Memory   # noqa: E402

STATIC = Path(__file__).resolve().parent.parent / "shortsforge" / "app" / "static"


class CompanionSkills(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.box = companion.Companion(self.tmp / "c.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_goal_steps_tick_and_finish(self):
        g = self.box.add_goal("Post 3 shorts this week", ["Make shorts", "Check titles", "Upload"])
        self.box.update_goal("post shorts", step=1)
        self.assertEqual([s["done"] for s in self.box.goals()[0]["steps"]], [True, False, False])
        self.box.update_goal(g["id"], step=2)
        self.box.update_goal(g["id"], step=3)
        self.assertEqual(self.box.goals(), [])                       # all steps ticked = goal done
        self.assertTrue(self.box.goals(include_done=True)[0]["done"])

    def test_goal_errors_are_friendly(self):
        with self.assertRaises(ValueError):
            self.box.add_goal("x")
        with self.assertRaises(ValueError):
            self.box.update_goal("nothing like it")

    def test_reminder_due_and_done(self):
        self.box.add_reminder("Call mum", minutes_from_now=0)
        self.box.add_reminder("Later thing", minutes_from_now=600)
        self.assertEqual([r["text"] for r in self.box.due()], ["Call mum"])
        self.box.finish_reminder("call mum")
        self.assertEqual(self.box.due(), [])
        self.assertEqual(len(self.box.reminders()), 1)

    def test_damaged_file_does_not_crash(self):
        (self.tmp / "c.json").write_text("{not json")
        self.assertEqual(self.box.goals(), [])

    def test_memory_search_and_forget_one(self):
        mem = Memory(self.tmp / "m.json")
        mem.add("My channel is about cooking")
        mem.add("I like the blur layout")
        self.assertEqual(companion.search_notes(mem.texts(), "which layout do I like"), ["I like the blur layout"])
        self.assertEqual(mem.forget("blur layout"), 1)
        self.assertEqual(mem.texts(), ["My channel is about cooking"])
        self.assertEqual(mem.forget(""), 0)

    def test_style_block_never_removes_app_control(self):
        self.assertIn("tone only", companion.STYLE_BLOCK)


class RouterIntents(unittest.TestCase):
    def test_offline_commands(self):
        self.assertEqual(router.parse("remind me to post at 6 pm")["intent"], "remind")
        r = router.parse("remind me to stretch in 30 minutes")
        self.assertEqual((r["text"], r["minutes"]), ("stretch", 30))
        self.assertEqual(router.parse("my reminders")["intent"], "reminders")
        self.assertEqual(router.parse("add goal post 3 shorts")["intent"], "goal")
        self.assertEqual(router.parse("my goals")["intent"], "goals")

    def test_old_commands_unchanged(self):
        self.assertEqual(router.parse("remember that I like blur")["intent"], "remember")
        self.assertEqual(router.parse("help")["intent"], "help")


class Security(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        os.environ["SHORTSFORGE_SAVE_DIR"] = str(cls.tmp / "saved")
        cls.state = server.AppState(cls.tmp / "out")
        cls.httpd = server.make_server(cls.state)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.state.port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def req(self, path, token=None, data=None, headers=None):
        r = urllib.request.Request(self.base + path, data=data, method="POST" if data is not None else "GET")
        if token is not False:
            r.add_header("X-Token", token or self.state.token)
        for k, v in (headers or {}).items():
            r.add_header(k, v)
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status, resp.headers
        except urllib.error.HTTPError as err:
            return err.code, err.headers

    def test_headers_on_page_and_errors(self):
        for status, headers in (self.req("/api/settings"), self.req("/api/settings", token="nope")):
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
            self.assertEqual(headers["X-Frame-Options"], "DENY")
            self.assertEqual(headers["Referrer-Policy"], "no-referrer")
            self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

    def test_other_website_cannot_post(self):
        status, _ = self.req("/api/chat", data=b"{}", headers={"Origin": "https://evil.example", "Content-Type": "application/json"})
        self.assertEqual(status, 403)
        status, _ = self.req("/api/chat/clear", data=b"{}", headers={"Origin": self.base})
        self.assertNotEqual(status, 403)

    def test_wrong_keys_are_logged_then_rate_limited(self):
        for _ in range(server.MAX_BAD_TRIES):
            self.assertEqual(self.req("/api/settings", token="wrong")[0], 403)
        # now even the RIGHT key waits (this address is blocked for a minute)
        self.assertEqual(self.req("/api/settings")[0], 403)
        log = (self.state.out_dir / "_security.log").read_text()
        self.assertIn("wrong key", log)
        self.assertNotIn(self.state.token, log)
        self.state.bad_tries.clear()
        self.assertEqual(self.req("/api/settings")[0], 200)

    def test_upload_only_accepts_videos(self):
        with self.assertRaises(ValueError):
            server.safe_upload_name("evil.exe")
        self.assertEqual(server.safe_upload_name("../../a b.mp4"), "a b.mp4")


class UiOrder(unittest.TestCase):
    def test_icons_script_loads_first(self):
        page = server.build_page().decode()
        self.assertLess(page.index("window.SF.icons ="), page.index("function play("))

    def test_no_double_play_icon_marker(self):
        self.assertIn("dataset.iconed = '1'", (STATIC / "editor.js").read_text())


if __name__ == "__main__":
    unittest.main()
