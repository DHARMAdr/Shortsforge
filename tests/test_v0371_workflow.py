"""
test_v0371_workflow.py - v0.37.1: the Windows build must give its pre-build check the ffmpeg folder.

WHY: build runs 52120004910 and 52122129568 FAILED because the "Forge must work" step ran the Forge tests without
     ffmpeg/ffprobe on PATH ("[WinError 2] The system cannot find the file specified"), so nothing was built.
HOW: read the workflow file and check the PATH line is inside that step; also check a missing ffmpeg gives a
     friendly sentence instead of a raw Windows error.
HOW TO IMPROVE: parse the YAML properly (needs PyYAML) instead of cutting the text at step names.
"""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


class WorkflowGate(unittest.TestCase):
    def test_gate_step_has_ffmpeg_on_path(self):
        text = (ROOT / ".github" / "workflows" / "build-windows.yml").read_text(encoding="utf-8")
        start = text.index("Forge must work")
        end = text.index("- name:", start + 10)
        step = text[start:end]
        self.assertIn("packaging", step)
        self.assertIn("assets", step)
        self.assertIn("$env:PATH", step, "the gate step must put the ffmpeg folder on PATH")


class FriendlyMissingFfmpeg(unittest.TestCase):
    def test_message_is_plain_english(self):
        from shortsforge.app import assistant

        class Fake(assistant.ToolBox):
            def __init__(self):                                  # skip the heavy setup; only run() is tested
                self.searches = 0

            def available(self):
                return [{"name": "boom"}]

            def t_boom(self):
                raise FileNotFoundError(2, "No such file or directory", "ffprobe")

        text, _label = Fake().run("boom", {})
        self.assertIn("ffmpeg", text)
        self.assertNotIn("WinError", text)


if __name__ == "__main__":
    unittest.main()
