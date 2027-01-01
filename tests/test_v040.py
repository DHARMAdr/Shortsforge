"""v0.40 tests: speech model choice + my words, wake word, voice package wiring, CI files. Each test says what it protects."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class SpeechModelChoice(unittest.TestCase):
    def setUp(self):
        from shortsforge.app import voice
        self.voice = voice
        self.saved = (voice._wanted, voice._active, dict(voice._loaded), voice._custom_words, dict(voice._fetch), voice._make)
        voice._loaded.clear()
        voice._fetch.update(state="ready", error="", name="")

    def tearDown(self):
        v = self.voice
        v._wanted, v._active, v._custom_words, v._make = self.saved[0], self.saved[1], self.saved[3], self.saved[5]
        v._loaded.clear(); v._loaded.update(self.saved[2]); v._fetch.clear(); v._fetch.update(self.saved[4])

    def test_small_is_default_and_unknown_values_fall_back(self):
        v = self.voice
        v.configure("banana", "")
        self.assertEqual(v._wanted, "small")
        v.configure("medium", "")
        self.assertEqual(v._wanted, "medium")

    def test_missing_big_model_uses_small_and_downloads_in_background(self):
        """Offline must keep working: while medium is missing, small answers."""
        v = self.voice
        made = []

        def fake_make(name, local_only):
            made.append((name, local_only))
            if name == "medium" and local_only:
                raise OSError("not on this PC")
            return "MODEL-" + name
        v._make = fake_make
        v.configure("medium", "")
        self.assertEqual(v._load(), "MODEL-small")            # small answers right away
        for _ in range(50):                                   # the background download finishes
            if v._fetch["state"] != "downloading":
                break
            time.sleep(0.05)
        self.assertEqual(v._fetch["state"], "ready")
        self.assertEqual(v._load(), "MODEL-medium")           # from now on medium is used
        self.assertEqual(v.status()["active"], "medium")

    def test_failed_download_is_reported_and_small_keeps_working(self):
        v = self.voice

        def fake_make(name, local_only):
            if name != "small":
                raise OSError("no internet")
            return "MODEL-small"
        v._make = fake_make
        v.configure("turbo", "")
        self.assertEqual(v._load(), "MODEL-small")
        for _ in range(50):
            if v._fetch["state"] != "downloading":
                break
            time.sleep(0.05)
        self.assertEqual(v._fetch["state"], "error")
        self.assertIn("no internet", v.status()["error"])
        self.assertEqual(v._load(), "MODEL-small")

    def test_my_words_are_cleaned_and_added_to_the_hint(self):
        v = self.voice
        self.assertEqual(v.clean_words("Dharma, ValorantClips;Nexora\nDharma, <script>, a b c d"), "Dharma, ValorantClips, Nexora, script")
        v.configure("small", "Dharma, ValorantClips")
        self.assertIn("Dharma, ValorantClips", v.hint())
        self.assertIn("ShortsForge", v.hint())
        self.assertLessEqual(len(v.clean_words(",".join("w%d" % i for i in range(200)))), 400)

    def test_my_words_never_turn_into_commands_by_the_junk_rule(self):
        """The junk rule uses only the built-in hint, so a command made of your words is still heard."""
        v = self.voice
        v.configure("small", "open, the, editor")
        self.assertFalse(v.is_junk("open the editor"))

    def test_settings_keep_only_known_voice_values(self):
        from shortsforge.app.settings import Settings
        with tempfile.TemporaryDirectory() as d:
            s = Settings(os.path.join(d, "s.json"))
            self.assertEqual(s.data["voice"]["model"], "small")
            s.update({"voice": {"model": "turbo", "words": "Dharma, <b>x</b>"}})
            self.assertEqual(s.data["voice"]["model"], "turbo")
            self.assertEqual(s.data["voice"]["words"], "Dharma, bxb")
            s.update({"voice": {"model": "../../evil"}})
            self.assertEqual(s.data["voice"]["model"], "small")


class SettingsPage(unittest.TestCase):
    def test_page_has_voice_controls(self):
        html = read("shortsforge", "app", "static", "index.html")
        for marker in ['id="voiceModel"', 'id="voiceWords"', 'id="voiceWake"', 'id="voiceSave"', "/api/voice/status"]:
            self.assertIn(marker, html)


class VoicePackageWiring(unittest.TestCase):
    """The app uses the reusable package (static/va.js) instead of its own copy of the sound code."""

    def test_va_js_is_in_sync_with_the_package(self):
        # If this fails: python tools/sync_voice_package.py
        r = subprocess.run(["python3", os.path.join(ROOT, "tools", "sync_voice_package.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_voice_js_uses_the_package_and_has_no_own_wav_writer(self):
        js = read("shortsforge", "app", "static", "voice.js")
        self.assertIn("SFVoicePkg", js)
        self.assertIn("P.Segmenter", js)
        self.assertIn("P.Wake", js)
        self.assertNotIn("const wavOf", js)             # the copy was removed
        self.assertNotIn("const threshold = ", js)      # the sentence cutter is the package's Segmenter now

    def test_page_loads_va_before_voice(self):
        from shortsforge.app import server
        page = server.build_page().decode("utf-8")
        self.assertLess(page.index("window.SFVoicePkg = {"), page.index("const P = window.SFVoicePkg"))

    def test_node_tests_of_the_package_pass(self):
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        files = [os.path.join(ROOT, "packages", "voice-assistant", "tests", f) for f in ("voice.test.js", "wake.test.js")]
        r = subprocess.run(["node", "--test"] + files, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-500:])


class BuildPipeline(unittest.TestCase):
    """The workflow must not use old (Node 20) action versions and must run the browser tests before the Windows build."""

    def test_no_old_action_versions(self):
        import glob
        old = re.compile(r"actions/(checkout|setup-python|upload-artifact|download-artifact|setup-node)@v([0-9]+)")
        minimum = {"checkout": 6, "setup-python": 6, "upload-artifact": 6, "download-artifact": 6, "setup-node": 6}
        for f in glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")):
            for name, ver in old.findall(open(f, encoding="utf-8").read()):
                self.assertGreaterEqual(int(ver), minimum[name], f"{os.path.basename(f)} uses actions/{name}@v{ver}")

    def test_windows_build_waits_for_browser_tests(self):
        y = read(".github", "workflows", "build-windows.yml")
        self.assertIn("browser-tests:", y)
        self.assertIn("needs: browser-tests", y)
        self.assertIn("run_ci.py", y)
        self.assertNotIn("softprops", y)

    def test_workflow_is_valid_yaml(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed")
        d = yaml.safe_load(read(".github", "workflows", "build-windows.yml"))
        self.assertEqual(set(d["jobs"]), {"browser-tests", "build"})


class SpeechDecoderPin(unittest.TestCase):
    def test_av_is_pinned_below_19(self):
        # av 19 made faster-whisper fail with 'metadata_errors' in the v0.40 Windows build
        self.assertRegex(read("requirements-app.txt"), r"(?m)^av>=\d+,<19\s*$")


class WakeWordSettings(unittest.TestCase):
    def test_wake_checkbox_and_event(self):
        html = read("shortsforge", "app", "static", "index.html")
        self.assertIn("sf:wake-changed", html)
        self.assertIn("sf-wake", read("shortsforge", "app", "static", "voice.js"))


if __name__ == "__main__":
    unittest.main()
