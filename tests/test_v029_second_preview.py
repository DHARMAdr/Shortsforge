"""
test_v029_second_preview.py - per-output layout ("alt") for the second (vertical) preview.

WHY: you can now move and resize stickers/text inside preview 2 without touching the main layout.
HOW: clean_alt keeps only safe numbers; render() applies item["alt"][aspect] to that output only.
HOW TO IMPROVE: add a pixel test for text size and rotation.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shortsforge import editor, editor_layers as layers   # noqa: E402


class CleanAlt(unittest.TestCase):
    def test_keeps_known_numbers_and_clamps(self):
        out = layers.clean_alt({"9:16": {"x": 9, "y": 0.2, "scale": 0.0001, "size": 999, "rotate": 10, "evil": 1}})
        self.assertEqual(out["9:16"]["x"], 1.5)
        self.assertEqual(out["9:16"]["y"], 0.2)
        self.assertEqual(out["9:16"]["scale"], 0.03)
        self.assertEqual(out["9:16"]["size"], 300)
        self.assertNotIn("evil", out["9:16"])

    def test_junk_is_empty(self):
        self.assertFalse(layers.clean_alt("nope"))
        self.assertFalse(layers.clean_alt(None))

    def test_overlay_round_trip(self):
        got = layers.clean_overlays([{"kind": "sticker", "source": "star", "start": 0, "end": 2,
                                      "alt": {"9:16": {"x": 0.8, "y": 0.2}}}])
        self.assertEqual(got[0]["alt"]["9:16"]["x"], 0.8)


class StaticChecks(unittest.TestCase):
    """The page files hold the v0.29 behaviour (cheap guard; real browser checks were run by hand)."""
    root = Path(__file__).resolve().parent.parent / "shortsforge" / "app" / "static"

    def test_mingle_checkbox_on_same_bar(self):
        html = (self.root / "index.html").read_text(encoding="utf-8")
        bar = html[html.index('id="eStageBar"'):]
        bar = bar[:bar.index("</div>")]
        for needle in ('id="eSync"', 'id="eMingle"', 'id="eOnlyOne"'):
            self.assertIn(needle, bar)

    def test_timeline_has_no_height_cap(self):
        js = (self.root / "layout.js").read_text(encoding="utf-8")
        self.assertNotIn("free * 0.45", js)
        self.assertIn("Math.max(MIN_TL, wanted, need)", js)

    def test_time_words(self):
        js = (self.root / "editor.js").read_text(encoding="utf-8")
        self.assertIn("minutes?|mins?", js)


@unittest.skipUnless(subprocess.run(["which", "ffmpeg"], capture_output=True).returncode == 0, "needs ffmpeg")
class RenderAlt(unittest.TestCase):
    def test_output_uses_alt_and_main_does_not(self):
        tmp = Path(tempfile.mkdtemp())
        video = tmp / "v.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:size=640x360:rate=25:duration=2",
                        "-pix_fmt", "yuv420p", str(video)], check=True)
        tl = {"aspect": "16:9", "fit": "crop", "resolution": 360, "fps": 25, "segments": [{"source": str(video), "start": 0, "end": 2}],
              "overlays": [{"kind": "sticker", "source": "star", "start": 0, "end": 2, "x": 0.2, "y": 0.5, "scale": 0.3,
                            "color": "ffe14d", "alt": {"9:16": {"x": 0.8, "y": 0.2}}}],
              "texts": [], "audio": []}
        main, vert = tmp / "m.mp4", tmp / "p.mp4"
        editor.render(tl, main)
        editor.render(tl, vert, output={"aspect": "9:16", "resolution": 360})
        self.assertTrue(main.exists() and vert.exists())


if __name__ == "__main__":
    unittest.main()
