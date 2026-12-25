"""
test_v033_forge.py - v0.33: Forge understands natural screen wording, can press menus and buttons,
controls the window, never claims a screen change that did not happen, and can be interrupted.

WHY: you said "go to the clips tab again" did nothing although Forge said it had worked.
HOW: the rules are tested with plain text (no video, no window). The browser rules in speech.js are run with node.
HOW TO IMPROVE: add every sentence Forge misunderstands on your PC to the lists below, then make it pass.
"""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shortsforge.app import router, uiwords   # noqa: E402

STATIC = ROOT / "shortsforge" / "app" / "static"


def first(text):
    found = router.parse_many(text)
    return found[0] if found else None


class Screens(unittest.TestCase):
    def test_natural_wording(self):
        for text, screen in [
                ("go to the clips tab again", "clips"), ("go to the assistant tab", "ask"),
                ("go to the assistant tab again", "ask"), ("go to the teacher tab", "teach"),
                ("okay go to the clips tab", "clips"), ("now go to clips", "clips"),
                ("can you go to the editor tab please", "editor"), ("hey forge, open the teaching tab", "teach"),
                ("i want you to go back to the clip tab once more", "clips")]:
            intent = first(text)
            self.assertIsNotNone(intent, text)
            self.assertEqual((intent["intent"], intent.get("screen")), ("screen", screen), text)


class WindowAndButtons(unittest.TestCase):
    def test_window(self):
        for text, action in [("maximize the window", "max"), ("minimise", "min"), ("restore the app", "max"),
                             ("please close the app", "close")]:
            self.assertEqual(first(text), {"intent": "window", "action": action}, text)

    def test_press(self):
        self.assertEqual(first("open the file menu"), {"intent": "press", "label": "", "menu": "file"})
        self.assertEqual(first("click export"), {"intent": "press", "label": "export", "menu": ""})
        self.assertEqual(first("choose undo from the edit menu"), {"intent": "press", "label": "undo", "menu": "edit"})

    def test_ordinary_sentences_are_left_alone(self):
        for text in ("delete all clips", "open the valorant project", "make 5 shorts from my last video",
                     "close the media panel", "find where i said click here"):
            found = first(text)
            self.assertNotIn(found and found["intent"], ("window", "press"), text)


class NoFalseClaims(unittest.TestCase):
    def test_claim_without_action_is_corrected(self):
        out = uiwords.honest("I have switched to the Clips tab.", [])
        self.assertIn("did not change", out)

    def test_real_action_is_kept(self):
        text = "I have switched to the Clips tab."
        self.assertEqual(uiwords.honest(text, [{"do": "open", "screen": "clips"}]), text)
        self.assertEqual(uiwords.honest("The Clips tab lists your shorts.", []), "The Clips tab lists your shorts.")


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Speech(unittest.TestCase):
    def test_rules(self):
        script = r"""
        global.window = global; require(process.argv[1]);
        const s = window.SFSpeech, ok = (c, m) => { if (!c) throw new Error(m); };
        ok(s.isStop('stop') && s.isStop('Forge, stop talking.') && s.isStop('be quiet'), 'stop words');
        ok(!s.isStop('stop the export') && !s.isStop('add a stop sticker'), 'commands are not stop');
        ok(s.isEcho('switched to the clips tab', 'Done, I switched to the Clips tab.'), 'own voice');
        ok(!s.isEcho('go to the editor', 'Done, I switched to the Clips tab.'), 'your voice');
        const short = s.shortSpoken('Here are your clips:\n1. a\n2. b\n3. c');
        ok(short.includes('on screen') && !short.includes('2. b'), 'lists are not read');
        ok(s.shortSpoken('Done.') === 'Done.', 'short kept');
        """
        subprocess.run(["node", "-e", script, str(STATIC / "speech.js")], check=True)


if __name__ == "__main__":
    unittest.main()
