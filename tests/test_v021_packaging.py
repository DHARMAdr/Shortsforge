"""
test_v021_packaging.py - checks for the Mac build pieces and the macOS PATH fallback.

WHY it exists:
    v0.21 adds a Mac app build. A real Mac is not available when we test, so these checks prove
    what CAN be proven here: the files exist and parse, the workflow is valid YAML, the Mac recipe
    lists the same data files as the Windows recipe, and paths.setup_environment adds Homebrew
    folders only on a Mac and never in front of the bundled ffmpeg.
HOW TO IMPROVE:
    - Run the real Mac build on GitHub and add a check on its self-test output.
"""
import ast
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shortsforge import paths  # noqa: E402


class MacBuildFiles(unittest.TestCase):
    def test_python_files_parse(self):
        for name in ("packaging/ShortsForge.mac.spec", "packaging/fetch_assets.py"):
            ast.parse((ROOT / name).read_text(encoding="utf-8"))

    def test_mac_spec_ships_the_same_data_as_windows(self):
        mac = (ROOT / "packaging/ShortsForge.mac.spec").read_text()
        win = (ROOT / "packaging/ShortsForge.spec").read_text()
        for needle in ('"games"', '"static"', "viral_profile.json", "shortsforge_app.py", "BUNDLE("):
            if needle != "BUNDLE(":
                self.assertIn(needle, win)
            self.assertIn(needle, mac)

    def test_workflows_are_valid_and_triggered(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("pyyaml not installed")
        for name in ("build-macos.yml", "build-windows.yml"):
            data = yaml.safe_load((ROOT / ".github/workflows" / name).read_text())
            triggers = data.get("on") or data.get(True)           # YAML reads the key `on` as True
            self.assertIn("workflow_dispatch", triggers)
            self.assertIn("push", triggers)

    def test_fetch_assets_has_mac_paths(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("fa", ROOT / "packaging/fetch_assets.py")
        fa = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fa)
        self.assertTrue(callable(fa.get_engine_mac) and callable(fa.get_ffmpeg_mac))


class MacPath(unittest.TestCase):
    def _run(self, platform):
        with mock.patch.dict(os.environ, {"PATH": "/usr/bin"}), mock.patch.object(sys, "platform", platform), \
                mock.patch("os.path.isdir", return_value=True), mock.patch.object(paths, "_roots", return_value=[]):
            paths.setup_environment()
            return os.environ["PATH"]

    def test_mac_gets_homebrew_at_the_end(self):
        value = self._run("darwin")
        self.assertTrue(value.startswith("/usr/bin"))
        self.assertIn("/opt/homebrew/bin", value)

    def test_linux_is_unchanged(self):
        self.assertEqual(self._run("linux"), "/usr/bin")


if __name__ == "__main__":
    unittest.main()
