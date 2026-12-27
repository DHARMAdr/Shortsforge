"""
test_v037_build_safety.py - stop a build that cannot run.

WHY: the Windows app is built with Python 3.11. One f-string that only newer Python understands made PyInstaller
     leave the whole command reader out, so every message to Forge failed (v0.35 and v0.36).
HOW: every .py file is compiled by the Python running the test (3.11 in the build), newer Python also looks for
     the 3.12-only f-string style, and the self-test list must name every file in shortsforge/app.
HOW TO IMPROVE: run the tests locally with Python 3.11 before pushing:  uv venv -p 3.11
"""
import sys
import tokenize
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FILES = sorted((ROOT / "shortsforge").rglob("*.py"))


def newer_only_fstrings(path: Path) -> list:
    """Line numbers where a quote or backslash sits inside {...} of an f-string (needs Python 3.12+)."""
    found, stack = [], []
    with tokenize.open(path) as handle:
        for token in tokenize.generate_tokens(handle.readline):
            kind = tokenize.tok_name[token.type]
            if stack and kind in ("STRING", "FSTRING_START"):
                quote = stack[-1]
                if token.string.lstrip("rRbBfFuU").startswith(quote) or "\\" in token.string:
                    found.append(token.start[0])
            if kind == "FSTRING_START":
                stack.append(token.string.lstrip("rRbBfFuU"))
            elif kind == "FSTRING_END":
                stack.pop()
    return found


class BuildSafety(unittest.TestCase):
    def test_every_file_compiles(self):
        for path in FILES:
            compile(path.read_text(encoding="utf-8-sig"), str(path), "exec")

    @unittest.skipIf(sys.version_info < (3, 12), "Python 3.11 already fails in the compile test")
    def test_no_fstring_that_only_new_python_reads(self):
        bad = {str(p.relative_to(ROOT)): newer_only_fstrings(p) for p in FILES if newer_only_fstrings(p)}
        self.assertEqual(bad, {})

    def test_selftest_checks_every_app_file(self):
        from shortsforge.app.desktop import APP_MODULES
        files = {p.stem for p in (ROOT / "shortsforge" / "app").glob("*.py")} - {"__init__", "desktop"}
        self.assertEqual(files - set(APP_MODULES), set())


if __name__ == "__main__":
    unittest.main()
