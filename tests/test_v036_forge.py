"""
test_v036_forge.py - everyday sentences must be understood without any AI connected.

WHY: in v0.35 "add captions", "export" or "delete the clip" were refused. Each line here is something a user says.
HOW: router.parse_many() is called directly (no video, no browser, no internet).
HOW TO IMPROVE: when Forge misses a sentence, add it to SENTENCES and add a line to commandbook.BOOK.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shortsforge.app import commandbook, router   # noqa: E402

SENTENCES = [
    "go to clips", "open the clips tab please", "hey forge go to the editor", "take me to settings", "add a video",
    "import a video", "add video to the editor", "play the video", "play", "pause", "start", "undo", "redo",
    "delete this", "delete the clip", "delete the last part", "split here", "cut here", "zoom in", "mute", "add text hello",
    "add captions", "add subtitles", "export", "export the video", "save", "new project", "maximize", "dark mode",
    "change theme", "what can you do", "help me", "speed it up", "make it faster", "turn the volume up",
    "rotate the video", "crop to vertical", "make it 9:16", "set aspect ratio to square", "trim the first 5 seconds",
    "go back", "close this", "cancel", "scroll down", "open the file menu", "click export", "select all", "copy",
    "paste", "add music", "record my voice", "take a screenshot", "freeze frame", "add a transition", "add a filter",
    "make it black and white", "change speed to 2x", "volume 50", "open the folder", "what time is it",
    "calculate 12 * 4", "open youtube", "download this video https://youtu.be/AbC123",
]


class Understood(unittest.TestCase):
    def test_every_sentence(self):
        missed = [s for s in SENTENCES if not router.parse_many(s)]
        self.assertEqual(missed, [])

    def test_two_in_one_sentence(self):
        self.assertEqual(len(router.parse_many("open the editor and then zoom in")), 2)


class Careful(unittest.TestCase):
    def test_link_keeps_capitals(self):
        self.assertEqual(commandbook.request("download this video https://youtu.be/AbC123")["url"], "https://youtu.be/AbC123")

    def test_question_never_starts_a_job(self):
        self.assertEqual(commandbook.request("how do I export")["intent"], "say")

    def test_long_requests_are_left_for_the_older_rules_and_the_ai(self):
        self.assertIsNone(commandbook.request("export the video but first make the captions yellow and move them up"))

    def test_greeting_only_answered_offline(self):
        self.assertIsNone(router.parse("hi"))                       # with an AI, the AI says hello back
        self.assertIn("Hello", commandbook.greeting("hi"))

    def test_sum_runs_no_code(self):
        self.assertEqual(commandbook.calculate("12 * 4"), "That is 48.")
        self.assertEqual(commandbook.calculate("__import__('os')"), "I could not work that out.")


if __name__ == "__main__":
    unittest.main()
