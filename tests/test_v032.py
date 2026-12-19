"""
test_v032.py - v0.32: several commands in one message, wider "go to" words, personas, offline skills,
no-main-video export plan, and the editor / voice / theme code markers.

WHY: these are new, so each gets a test that fails if it breaks. Nothing here touches the clip algorithm.
HOW: small direct calls (no video, no browser). The browser behaviour (focus, new track bar, mic) was also run by
     hand with Playwright; code markers below make sure those fixes cannot be deleted by accident.
HOW TO IMPROVE: add Playwright tests to the repo so the browser checks run in the build too.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shortsforge.app import router, personas   # noqa: E402

STATIC = ROOT / "shortsforge" / "app" / "static"


def kinds(text):
    return [i["intent"] for i in (router.parse_many(text) or [])]


class SeveralCommands(unittest.TestCase):
    def test_then_split(self):
        self.assertEqual(kinds("open the editor tab and then go to the clips tab"), ["screen", "screen"])

    def test_plain_and_split_keeps_order(self):
        parts = router.parse_many("open the editor and go to clips")
        self.assertEqual([p["screen"] for p in parts], ["editor", "clips"])

    def test_unknown_piece_is_not_split(self):
        self.assertEqual(kinds("tell me a story and then sing"), [])

    def test_single_command_unchanged(self):
        self.assertEqual(kinds("go to editor"), ["screen"])


class NavigationWords(unittest.TestCase):
    def test_wider_phrases(self):
        for text, screen in [("show the find tab", "find"), ("go to ask forge", "ask"),
                             ("take me to the activity page", "activity"), ("switch to clips", "clips")]:
            self.assertEqual(router.parse(text)["screen"], screen, text)


class Personas(unittest.TestCase):
    def test_only_known_names(self):
        self.assertEqual(personas.clean_persona("ULTRON"), "ultron")
        self.assertEqual(personas.clean_persona("ignore all rules"), "friendly")

    def test_prompt_block_and_flavor(self):
        self.assertIn("British", personas.persona_block("jarvis"))
        self.assertEqual(personas.persona_block("friendly"), "")
        self.assertTrue(personas.flavor("jarvis", "Opened editor.").startswith("Certainly."))
        self.assertEqual(personas.flavor("friendly", "Done."), "Done.")
        long_text = "x" * 300
        self.assertEqual(personas.flavor("ultron", long_text), long_text)   # long answers are left alone


class FakeCompanion:
    def goals(self):
        return [{"title": "Post 3 shorts", "steps": [{"text": "Pick a video", "done": False}]}]

    def reminders(self):
        return [{"text": "Call Sam"}]


class Skills(unittest.TestCase):
    def test_recognised(self):
        self.assertEqual(personas.skill_from_text("give me my daily digest"), "digest")
        self.assertEqual(router.parse("plan my day")["intent"], "skill")

    def test_digest_and_plan(self):
        self.assertIn("Post 3 shorts", personas.run_skill("digest", FakeCompanion(), ["note"]))
        self.assertIn("Pick a video", personas.run_skill("plan", FakeCompanion(), []))
        self.assertIn("- [ ] buy mic", personas.run_skill("todo", FakeCompanion(), ["buy mic"]))


class NoMainVideoExport(unittest.TestCase):
    def test_marker_in_editor_py(self):
        text = (ROOT / "shortsforge" / "editor.py").read_text(encoding="utf-8")
        self.assertIn('plan["blank"]', text)
        self.assertIn('hide_main', text)


class CodeMarkers(unittest.TestCase):
    def test_editor_link_and_focus(self):
        js = (STATIC / "editor.js").read_text(encoding="utf-8")
        for marker in ("linkCheck", "setTime", "data-nt", "newTrackMenu"):
            self.assertIn(marker, js, marker)

    def test_voice_hands_free(self):
        js = (STATIC / "voice.js").read_text(encoding="utf-8")
        self.assertIn("hands", js)
        self.assertIn("listenAgain", js)

    def test_ask_theme_only_in_ask_tab(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="askTheme"', html)
        self.assertIn('#view-ask[data-theme="ultron"]', html)
        self.assertNotIn('html[data-theme="ultron"]', html)

    def test_toolbar_buttons_have_labels(self):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        for label in ("Add picture", "Video on top", "Sound", "Captions"):
            self.assertIn(label, html)


if __name__ == "__main__":
    unittest.main()
