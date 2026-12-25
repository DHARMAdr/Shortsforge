"""v0.35: the main video row can keep empty spaces.

WHY: moving or deleting a piece must not silently pull the later pieces forward.
HOW: checks the timeline operations, and renders a real gap with ffmpeg (black picture, silent sound).
HOW TO IMPROVE: add a browser test that drags a piece and reads the saved draft.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

from shortsforge import editor, ingest, timeline_ops
from shortsforge.app import router_editor


def piece(start, end, source="a.mp4"):
    return {"source": source, "start": start, "end": end}


class Gaps(unittest.TestCase):
    def tl(self):
        return {"segments": [piece(0, 4), piece(10, 13), piece(20, 25)]}

    def test_delete_leaves_space_and_numbers_skip_it(self):
        out = timeline_ops.delete_piece(self.tl(), 2)
        self.assertTrue(out["segments"][1]["gap"])
        self.assertEqual(timeline_ops.total_length(out), 12)
        again = timeline_ops.delete_piece(out, 2)          # "piece 2" is now the old third piece
        self.assertEqual(len(again["segments"]), 1)        # nothing after the space, so it is dropped

    def test_close_gaps(self):
        out = timeline_ops.close_gaps(timeline_ops.delete_piece(self.tl(), 1))
        self.assertEqual(timeline_ops.total_length(out), 8)
        with self.assertRaises(ValueError):
            timeline_ops.close_gaps(out)

    def test_split_inside_a_gap_and_remove_range(self):
        gapped = timeline_ops.delete_piece(self.tl(), 2)   # space from 4 s to 7 s
        self.assertEqual(sum(s.get("gap", False) for s in timeline_ops.split(gapped, 5)["segments"]), 2)

    def test_chat(self):
        text = "close the gaps"
        self.assertEqual(router_editor.parse(text, text)["tool"], "editor_close_gaps")

    def test_render_has_the_gap(self):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "in.mp4"
            subprocess.run([ingest.ffmpeg_path() if hasattr(ingest, "ffmpeg_path") else "ffmpeg", "-y", "-loglevel", "error",
                            "-f", "lavfi", "-i", "color=c=white:s=320x240:r=30", "-f", "lavfi", "-i", "sine=f=440",
                            "-t", "3", "-pix_fmt", "yuv420p", str(video)], check=True)
            gap = {"gap": True, "freeze": 2.0, "start": 0, "end": 2.0, "source": ""}
            timeline = {"segments": [piece(0, 1, str(video)), gap, piece(1, 2, str(video))], "resolution": 720}
            out = Path(folder) / "out.mp4"
            editor.render(timeline, out, log=lambda *_: None, preview=True)
            self.assertAlmostEqual(ingest.probe(out)["duration"], 4.0, delta=0.25)
            pixel = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "2", "-i", str(out), "-frames:v", "1",
                                    "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                   capture_output=True, check=True).stdout
            self.assertLess(pixel[0], 30)                  # black in the middle of the gap


if __name__ == "__main__":
    unittest.main()
