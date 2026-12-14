"""
test_v028_effect_amount.py - the new effect strength ("amount").

WHY: strength must never break an export, and 1.0 must keep the old look exactly.
HOW: builds the filter text for every effect at three strengths and renders one tiny real clip per effect.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from shortsforge import editor


class AmountTest(unittest.TestCase):
    def test_clean_defaults_and_limits(self):
        self.assertEqual(editor.clean_fx({"effect": "blur"})["amount"], 1.0)
        self.assertEqual(editor.clean_fx({"effect": "blur", "amount": 99})["amount"], 2.0)
        self.assertEqual(editor.clean_fx({"effect": "blur", "amount": 0})["amount"], 0.25)

    def test_amount_one_keeps_the_old_filters(self):
        kind, chain = editor.fx_chain(editor.clean_fx({"effect": "blur"}), 0, 5, 1080, 1920)
        self.assertIn("gblur=sigma=10.00", chain)
        kind, chain = editor.fx_chain(editor.clean_fx({"effect": "glitch"}), 0, 5, 1080, 1920)
        self.assertIn("rgbashift=rh=14:bh=-14", chain)

    def test_every_effect_every_strength_makes_a_filter(self):
        for name in editor.EFFECTS:
            if name == "none":
                continue
            for a in (0.25, 1.0, 2.0):
                kind, chain = editor.fx_chain(editor.clean_fx({"effect": name, "amount": a}), 0, 5, 1080, 1920)
                self.assertTrue(chain, (name, a))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
    def test_real_render_of_each_effect_at_low_and_high_strength(self):
        tmp = Path(tempfile.mkdtemp())
        src = tmp / "s.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=15:d=2", "-pix_fmt",
                        "yuv420p", str(src)], check=True)
        for name in editor.EFFECTS:
            if name == "none":
                continue
            for a in (0.25, 2.0):
                tl = {"aspect": "9:16", "fit": "crop", "resolution": 360, "fps": 15,
                      "segments": [{"source": str(src), "start": 0, "end": 1.5, "effect": name, "amount": a}]}
                out = tmp / f"o_{name.replace(' ', '_')}_{a}.mp4"
                editor.render(tl, out, log=lambda *_: None)
                self.assertGreater(out.stat().st_size, 1000, (name, a))


if __name__ == "__main__":
    unittest.main()
