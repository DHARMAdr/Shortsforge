"""v0.35: routines and the disk-space question.

WHY: a routine must run several normal commands, and must never hide a delete inside.
HOW: reads messages with the router, then saves and runs routines in a temporary folder.
HOW TO IMPROVE: test a routine whose step starts a background job.
"""
import tempfile
import types
import unittest

from shortsforge.app import router, skills


class Routines(unittest.TestCase):
    def test_reading(self):
        one = router.parse_many("make a routine called focus: open the editor then close the gaps")
        self.assertEqual(one, [{"intent": "routine_save", "name": "focus", "steps": ["open the editor", "close the gaps"]}])
        self.assertEqual(router.parse("run my focus routine")["name"], "focus")
        self.assertEqual(router.parse("how much disk space is left")["intent"], "disk")
        self.assertEqual(router.parse("list my skills")["intent"], "routines")

    def test_save_run_delete(self):
        with tempfile.TemporaryDirectory() as folder:
            box = types.SimpleNamespace(state=types.SimpleNamespace(out_dir=folder), ui=[], remote=False)
            box.run = lambda name, args: (box.ui.append(args) or "{}", name)    # stands in for the real tools
            run = lambda text: router.execute(router.parse(text), box, None)[0]
            self.assertIn("Saved", run("make a routine called tour: open the clips tab then open the editor"))
            run("run routine tour")
            self.assertEqual(len(box.ui), 2)
            self.assertIn("tour", run("list my routines"))
            self.assertIn("Deleted", run("delete routine tour"))
            self.assertIn("GB free", run("check disk space"))

    def test_refuses_risky_or_unknown_steps(self):
        with tempfile.TemporaryDirectory() as folder:
            ok = lambda step: router.parse_many(step) is not None
            self.assertIn("will not", skills.save(folder, "x", ["delete all clips"], ok))
            self.assertIn("do not understand", skills.save(folder, "x", ["dance for me"], ok))
            self.assertEqual(skills.mine(folder), {})


if __name__ == "__main__":
    unittest.main()
