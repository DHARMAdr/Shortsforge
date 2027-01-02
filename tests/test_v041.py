"""v0.41 tests: the FAST speech engine (tinyasr) - settings, fall-back to Whisper, packaging, and (when the library is
built, e.g. in the GitHub Linux job or after `python packaging/build_tinyasr.py`) a real spoken sentence."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "voice_mock"))

from shortsforge.app import fastasr, voice   # noqa: E402
from shortsforge.app.settings import Settings   # noqa: E402


def read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")


class Choice(unittest.TestCase):
    def test_default_engine_is_whisper_and_only_known_values_are_kept(self):
        import tempfile
        s = Settings(Path(tempfile.mkdtemp()) / "settings.json")
        self.assertEqual(s.data["voice"]["engine"], "whisper")
        s.update({"voice": {"engine": "fast"}})
        self.assertEqual(s.data["voice"]["engine"], "fast")
        s.update({"voice": {"engine": "<script>"}})
        self.assertEqual(s.data["voice"]["engine"], "whisper")

    def test_fast_engine_problem_falls_back_to_whisper(self):
        # no library here -> ValueError inside fastasr -> voice.transcribe_audio must go on with Whisper (which we fake)
        old_env = os.environ.pop("SHORTSFORGE_TINYASR", None)
        calls = []
        try:
            voice.configure("small", "", "fast")
            original_load = voice._load
            class Fake:
                def transcribe(self, name, **options):
                    calls.append("whisper")
                    class Seg: text = "hello there"; no_speech_prob = 0.0; avg_logprob = -0.1; compression_ratio = 1.0
                    return [Seg()], None
            voice._load = lambda: Fake()
            import io, wave, math, struct
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
                w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i / 7))) for i in range(16000)))
            real_folder = fastasr.assets_folder
            fastasr.assets_folder = lambda: None                   # pretend the engine is not installed
            try:
                voice.transcribe_audio(buf.getvalue(), "en")
            finally:
                fastasr.assets_folder = real_folder
            self.assertEqual(calls, ["whisper"])
        finally:
            voice._load = original_load
            voice.configure("small", "", "whisper")
            if old_env:
                os.environ["SHORTSFORGE_TINYASR"] = old_env

    def test_unknown_language_and_bad_wav_are_reported_not_crashed(self):
        with self.assertRaises(ValueError):
            fastasr.transcribe_wav(b"RIFFxxxx", "en")
        self.assertIn("hi", fastasr.MODEL_FOR)
        self.assertEqual(fastasr.MODEL_FOR["en"], "en-es-it-pt.tzf")


class Wiring(unittest.TestCase):
    def test_settings_page_has_the_engine_choice(self):
        html = read("shortsforge", "app", "static", "index.html")
        self.assertIn('id="voiceEngine"', html)
        self.assertIn("engine: vEngine.value", html)

    def test_workflow_builds_and_tests_the_engine(self):
        y = read(".github", "workflows", "build-windows.yml")
        self.assertIn("packaging/build_tinyasr.py", y)
        self.assertIn("packaging\\assets\\tinyasr dist\\ShortsForge\\tinyasr", y)
        self.assertIn("SF_FASTTEST", y)
        self.assertIn("tests.test_v041", y)

    def test_build_script_pins_a_commit_and_adds_cdylib(self):
        b = read("packaging", "build_tinyasr.py")
        self.assertRegex(b, r'COMMIT = "[0-9a-f]{40}"')
        self.assertIn("cdylib", b)


@unittest.skipUnless(fastasr.available(), "fast engine not built here (python packaging/build_tinyasr.py)")
class RealEngine(unittest.TestCase):
    def test_it_understands_a_spoken_sentence(self):
        import tempfile
        import tts
        path = os.path.join(tempfile.mkdtemp(), "s.wav")
        tts.save(path, "Please make five shorts from my last video")
        text = fastasr.transcribe_wav(open(path, "rb").read(), "en-IN", "Dharma").lower()
        self.assertTrue("five" in text and "video" in text, text)

    def test_silence_gives_no_words(self):
        import io, wave
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * 16000)
        self.assertEqual(fastasr.transcribe_wav(buf.getvalue(), "en"), "")

    def test_hindi_model_loads(self):
        self.assertIn("hi", fastasr.languages())
        import io, wave
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * 8000)
        fastasr.transcribe_wav(buf.getvalue(), "hi-IN")        # must not raise


if __name__ == "__main__":
    unittest.main()
