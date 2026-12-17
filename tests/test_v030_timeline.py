"""
test_v030_timeline.py - v0.30: pictures on the main row, a result that is longer than the main video,
the Library "light leak" transition, vertical flip, and guards for the page code.

WHY: the user reported that an image could not be put on the main row, that the preview stopped at the end of
     the main video, and that several editor controls were not linked. These tests keep those fixes.
HOW: render() is run on a tiny made-up video; the page files are checked for the key lines (the real browser
     checks were run by hand with Playwright and are listed in PROJECT.md).
HOW TO IMPROVE: drive the page with Playwright inside the test run (needs a browser on the build machine).
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shortsforge import editor   # noqa: E402

STATIC = Path(__file__).resolve().parent.parent / "shortsforge" / "app" / "static"


def make_video(path, seconds=2):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=160x90:rate=10:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)


def picture(path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:size=64x64:duration=1", "-frames:v", "1", str(path)], check=True)


class MainRowAndLength(unittest.TestCase):
    def test_picture_on_main_row_after_the_video_makes_result_longer(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); v, img = d / "v.mp4", d / "p.png"
            make_video(v, 2); picture(img)
            tl = {"aspect": "16:9", "resolution": 360, "fps": 10, "segments": [{"source": str(v), "start": 0, "end": 2}],
                  "overlays": [{"kind": "image", "source": str(img), "start": 3, "end": 4.5, "x": .5, "y": .5, "scale": .5, "track": "main"}],
                  "tracks": [{"id": "main", "name": "V1", "layer": 0}]}
            length = editor.render(tl, d / "o.mp4")
            self.assertGreater(length, 4.3)          # the picture sits on the main row at 3..4.5 s, so the result runs to 4.5 s

    def test_flip_vertical_is_accepted_and_changes_the_picture(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); v = d / "v.mp4"; make_video(v, 1)
            seg = {"source": str(v), "start": 0, "end": 1}
            editor.render({"aspect": "16:9", "resolution": 360, "fps": 10, "segments": [seg]}, d / "a.mp4")
            editor.render({"aspect": "16:9", "resolution": 360, "fps": 10, "segments": [dict(seg, flip_v=True)]}, d / "b.mp4")
            self.assertEqual(editor.clean({"segments": [dict(seg, flip_v=True)]})["segments"][0]["flip_v"], True)
            self.assertNotEqual((d / "a.mp4").read_bytes(), (d / "b.mp4").read_bytes())


class LightLeak(unittest.TestCase):
    def test_listed_and_expression_runs_in_ffmpeg(self):
        self.assertIn("light leak", editor.TRANSITIONS)
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=10:duration=2",
                            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=10:duration=2",
                            "-filter_complex", f"[0:v][1:v]xfade=transition=custom:expr='{editor.LIGHT_LEAK_EXPR}':duration=1:offset=1[v]",
                            "-map", "[v]", "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[:300])

    def test_preview_and_icon_know_it(self):
        self.assertIn("case 'light leak'", (STATIC / "editor.js").read_text(encoding="utf-8"))
        self.assertIn("'light leak'", (STATIC / "libicons.js").read_text(encoding="utf-8"))


class PageGuards(unittest.TestCase):
    js = (STATIC / "editor.js").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")

    def test_result_length_drives_the_player(self):
        self.assertIn("const resultEnd =", self.js)
        self.assertIn("now = Math.max(0, Math.min(t, resultEnd()))", self.js)
        self.assertIn("past = !!o && now > mainLength()", self.js)

    def test_drop_does_not_invent_a_track(self):
        self.assertNotIn("gets its OWN real row", self.js)
        self.assertNotIn("if (clash) item.track = newTrack", self.js)

    def test_main_row_takes_other_items(self):
        self.assertIn("laneItems(T, mainLength())", self.js)
        self.assertNotIn("(k === 'v' || T.id !== 'main')", self.js)

    def test_frozen_time_scale_and_corner_label(self):
        self.assertIn("function freezeRuler", self.js)
        self.assertIn('<div class="thspace"', self.js)
        self.assertNotIn('<em class="rlabel">', self.js)

    def test_properties_follow_the_picture(self):
        self.assertIn("function syncInspector", self.js)
        self.assertIn("leaveFields()", self.js)

    def test_extract_sound_is_reachable(self):
        self.assertIn('id="eSound"', self.html)
        self.assertIn("data-c=\\\"sound\\\"", self.js.replace('data-c="sound"', 'data-c=\\"sound\\"'))

    def test_tools_follow_the_chosen_row(self):
        self.assertIn("function target()", self.js)
        self.assertIn("under(T.id)", self.js)

    def test_teach_tab_is_left_aligned(self):
        self.assertIn("#view-teach { text-align: left;", self.html)


if __name__ == "__main__":
    unittest.main()
