"""v0.39 tests: no random commands from silence/echo, voice detector rules, editor split CSS, voice package.
Written in simple steps; each test says what it protects."""
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(ROOT, "shortsforge", "app", "static")


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class VoiceServerSide(unittest.TestCase):
    def test_hint_has_no_commands(self):
        """The old hint was a list of commands. Whisper printed it back on silence and Forge ran it."""
        from shortsforge.app import voice, router
        self.assertNotIn("open the editor", voice.HINT.lower())
        self.assertIsNone(router.parse_many(voice.HINT))

    def test_junk_is_dropped(self):
        from shortsforge.app import voice
        for t in ["Thank you.", "thanks for watching", "you", "ShortsForge, Forge", "timeline captions", "", "  "]:
            self.assertTrue(voice.is_junk(t), t)
        for t in ["open the editor", "zoom in", "go to clips"]:
            self.assertFalse(voice.is_junk(t), t)

    def test_silent_wav_is_not_sent_to_whisper(self):
        import struct
        from shortsforge.app import voice

        def wav(samples):
            data = struct.pack("<%dh" % len(samples), *samples)
            return b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16) + b"data" + struct.pack("<I", len(data)) + data
        self.assertTrue(voice.wav_is_silent(wav([0] * 16000)))
        self.assertTrue(voice.wav_is_silent(wav([3, -3] * 8000)))            # room hiss
        self.assertFalse(voice.wav_is_silent(wav([6000, -6000] * 8000)))     # real sound
        self.assertFalse(voice.wav_is_silent(b"\x1aE\xdf\xa3 webm bytes"))   # other formats: let Whisper try

    def test_silence_returns_empty_without_model(self):
        from shortsforge.app import voice
        silent = b"RIFF" + b"\0\0\0\0" + b"WAVEfmt " + b"\0" * 16 + b"data" + b"\0\0\0\0" + b"\0" * 32000
        self.assertEqual(voice.transcribe_audio(silent, language="en"), "")


class RouterGuards(unittest.TestCase):
    def test_forge_own_sentences_are_not_commands(self):
        from shortsforge.app import router
        for t in ["I have opened the clips tab for you", "Here are your clips", "The rest is on screen", "I did not understand that"]:
            self.assertIsNone(router.parse_many(t), t)

    def test_real_commands_still_work(self):
        from shortsforge.app import router
        got = router.parse_many("open the editor then go to clips")
        self.assertEqual([g["intent"] for g in got], ["screen", "screen"])


class EditorSplit(unittest.TestCase):
    def test_no_css_forces_the_split(self):
        """Root cause of the stuck divider: min-height 400px / clamp() on the preview row beat layout.js."""
        html = read("shortsforge", "app", "static", "index.html")
        self.assertNotIn("max(var(--top-h, 46%), 400px)", html)
        self.assertNotIn("clamp(250px, 34vh, 330px)", html)
        self.assertNotIn("#view-editor .tlwrap { min-height: 230px", html)
        self.assertIn("flex: 0 0 var(--top-h, 46%)", html)

    def test_layout_js_keeps_a_hand_set_top(self):
        js = read("shortsforge", "app", "static", "layout.js")
        self.assertIn("topManual", js)
        self.assertIn("saved.top = topManual", js)


class VoiceFront(unittest.TestCase):
    def test_voice_js_rules(self):
        # v0.40: the sentence cutter (half-duplex, barge-in) moved into the package copy static/va.js
        js = read("shortsforge", "app", "static", "voice.js") + read("shortsforge", "app", "static", "va.js")
        for marker in ["HALF-DUPLEX", "createScriptProcessor", "looksLikeForge", "bargeThreshold", "closeMic"]:
            self.assertIn(marker, js)
        self.assertNotIn("new MediaRecorder", js)        # the per-sentence recorder caused lost words

    @unittest.skipUnless(shutil.which("node"), "node is needed")
    def test_echo_rule_in_speech_js(self):
        code = ("global.window={};require(%r);const S=window.SFSpeech;"
                "console.log(JSON.stringify([S.isEcho('opened the editor tab','Opened the editor tab.'),"
                "S.isEcho('go to the editor','Switched to the editor tab',true),S.isEcho('zoom in','Opened the editor tab.',true)]))"
                % os.path.join(STATIC, "speech.js"))
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.stdout.strip(), "[true,true,false]", out.stderr)


class VoicePackage(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node is needed")
    def test_package_tests_pass(self):
        folder = os.path.join(ROOT, "packages", "voice-assistant", "tests")
        files = [os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".test.js")]
        out = subprocess.run(["node", "--test"] + files, capture_output=True, text=True, timeout=120)
        self.assertEqual(out.returncode, 0, out.stdout[-1500:])
        self.assertRegex(out.stdout, r"# fail 0")

    def test_package_has_the_plan_parts(self):
        base = os.path.join(ROOT, "packages", "voice-assistant")
        for rel in ["package.json", "README.md", "src/states.js", "src/controller.js", "src/audio.js", "src/providers.js",
                    "src/ui.js", "src/voice-assistant.css", "src/index.d.ts", "adapters/shortsforge-adapter.js"]:
            self.assertTrue(os.path.exists(os.path.join(base, rel)), rel)


if __name__ == "__main__":
    unittest.main()
