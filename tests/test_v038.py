"""
test_v038.py - v0.38: speech accuracy fix, several commands, mic look markers, one-video-at-a-time, AI dropdown.

WHY: the voice used to guess the language (gibberish / Indonesian / Chinese). These tests lock that fix in.
HOW: a FAKE Whisper model is used (the real one is a big download), so we test OUR logic: language is passed,
     unsure words are dropped, another-alphabet output is rejected, the hint is given. Code markers check the page.
HOW TO IMPROVE: add a recorded WAV of a real voice and run the real model on a PC that has it.
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shortsforge.app import router, voice   # noqa: E402

STATIC = ROOT / "shortsforge" / "app" / "static"


def seg(text, lp=-0.2, ns=0.01, cr=1.2):
    return SimpleNamespace(text=text, avg_logprob=lp, no_speech_prob=ns, compression_ratio=cr)


class FakeModel:
    def __init__(self, segments):
        self.segments, self.calls = segments, []

    def transcribe(self, name, **options):
        self.calls.append(options)
        return iter(self.segments), SimpleNamespace(language="en")


class SpeechAccuracy(unittest.TestCase):
    def run_with(self, segments, **kw):
        fake = FakeModel(segments)
        old = voice._load
        voice._load = lambda: fake
        try:
            return voice.transcribe_audio(b"x" * 2000, **kw), fake
        finally:
            voice._load = old

    def test_language_is_locked_to_english_by_default(self):
        _text, fake = self.run_with([seg("open the editor")])
        self.assertEqual(fake.calls[0]["language"], "en")          # the ROOT CAUSE fix

    def test_en_in_becomes_en_and_auto_means_guess(self):
        self.assertEqual(voice.clean_language("en-IN"), "en")
        self.assertEqual(voice.clean_language("auto"), "")
        self.assertEqual(voice.clean_language("<script>"), "en")

    def test_hint_is_given(self):
        _t, fake = self.run_with([seg("go to clips")])
        # v0.39: the hint is only names/nouns now (a command-like hint was played back by Whisper and run as commands)
        self.assertIn("ShortsForge", fake.calls[0]["initial_prompt"])
        self.assertNotIn("go to clips", fake.calls[0]["initial_prompt"])

    def test_unsure_and_looping_parts_are_dropped(self):
        text, _f = self.run_with([seg("open the editor"), seg("terima kasih", lp=-1.9), seg("la la la la", cr=3.5),
                                  seg("hmm", lp=-0.9, ns=0.8)])
        self.assertEqual(text, "open the editor")

    def test_other_alphabet_rejected_when_english_locked(self):
        text, _f = self.run_with([seg("请打开编辑器")])
        self.assertEqual(text, "")

    def test_other_alphabet_allowed_for_hindi(self):
        text, _f = self.run_with([seg("एडिटर खोलो")], language="hi-IN")
        self.assertEqual(text, "एडिटर खोलो")

    def test_partial_pass_is_quick(self):
        _t, fake = self.run_with([seg("open")], partial=True)
        self.assertEqual(fake.calls[0]["beam_size"], 1)


class SeveralCommands(unittest.TestCase):
    def kinds(self, text):
        return [i.get("intent") for i in (router.parse_many(text) or [])]

    def test_three_commands(self):
        self.assertEqual(self.kinds("uh open the editor, then go to clips and then zoom in please"), ["screen", "screen", "ui"])

    def test_unknown_piece_is_reported_not_fatal(self):
        self.assertEqual(self.kinds("open the editor and then blah blah gibberish"), ["screen", "unknown"])

    def test_plain_story_not_split(self):
        self.assertEqual(self.kinds("tell me a story and then sing"), [])

    def test_unknown_reply_text(self):
        class Box:
            ui = []
        reply, _acts = router.execute_many([{"intent": "unknown", "text": "xyz"}], Box(), None)
        self.assertIn("did not understand", reply)


class PageMarkers(unittest.TestCase):
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "voice.js").read_text(encoding="utf-8")

    def test_mic_states(self):
        for state in ("off", "listening", "processing", "speaking", "error"):
            self.assertIn(f'.mic[data-vstate="{state}"]' if state != "off" else "setVState(hands ? 'listening' : 'off')", self.html + self.js)
        self.assertIn("prefers-reduced-motion", self.html)
        self.assertIn("--lvl", self.js)

    def test_live_typing_and_language(self):
        self.assertIn("partial=1", self.js)
        self.assertIn("createScriptProcessor", self.js)   # v0.39: one open microphone cut into sentences (no MediaRecorder)
        self.assertIn("echoCancellation", self.js)
        self.assertIn("/api/voice?lang=", self.js)

    def test_single_video_playback(self):
        self.assertIn("document.addEventListener('play'", self.html)
        self.assertIn("closest('#view-editor')", self.html)

    def test_active_ai_dropdown(self):
        for marker in ('id="activeAI"', 'id="activeAISave"', 'value="builtin"', 'value="openai"', 'value="anthropic"', 'id="voiceLang"'):
            self.assertIn(marker, self.html)


class ServerSavesProvider(unittest.TestCase):
    def test_provider_only_save(self):
        import tempfile
        from shortsforge.app import settings
        with tempfile.TemporaryDirectory() as folder:
            store = settings.Settings(Path(folder) / "settings.json")
            store.update({"provider": "builtin"})
            self.assertEqual(store.data["provider"], "builtin")
            with self.assertRaises(ValueError):
                store.update({"provider": "bogus"})


if __name__ == "__main__":
    unittest.main()
