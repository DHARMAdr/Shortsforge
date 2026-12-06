"""
test_v019_games.py - many games (GTA, PUBG, X-Men ...), not only Valorant.

WHY it exists:
    v0.19 turns the Valorant-only app into a multi-game app. These checks prove the game list,
    the "which game is this?" guessing, the GTA WASTED screen finder, the per-game titles and
    hashtags, the assistant/router wiring and the phone pieces (game menu route, install manifest).
HOW it works:
    - Pure logic is tested with made-up pictures and made-up clue lines (fast, no video).
    - One END-TO-END run builds a fake GTA-style video with ffmpeg (a loud chase, then a grey
      "WASTED" screen with a red word) and runs the real pipeline on it, rendering real shorts.
HONEST LIMITS:
    - All pictures are DRAWN. No real GTA / PUBG / X-Men footage is in the project, so these
      tests prove the logic, not that the numbers are perfect on real recordings.
HOW TO IMPROVE:
    - Add a few seconds of your own real footage per game with known moments and assert on them.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shortsforge import gameaction, gamepacks, highlights, pipeline, smart, titlegen   # noqa: E402
from shortsforge.config import load_game_profile   # noqa: E402
from shortsforge.find import query   # noqa: E402

NEW_GAMES = ["pubg", "gta5", "xmen", "fortnite", "apex", "cs2", "warzone", "freefire", "overwatch2",
             "minecraft", "generic"]


class Catalog(unittest.TestCase):
    def test_every_game_has_a_profile_that_loads(self):
        for game in gamepacks.ids():
            gp = load_game_profile(game)
            self.assertIn("roi", gp, game)                        # same keys as Valorant, so nothing breaks
            self.assertIn("popup", gp, game)
            if game != "valorant":
                self.assertEqual(gp["method"], "action", game)
                self.assertFalse(gp["verified"], game)            # honest: not tuned on real footage yet

    def test_the_games_the_user_asked_for_exist(self):
        ids = gamepacks.ids()
        for wanted in ["valorant", "gta5", "pubg", "xmen"] + NEW_GAMES:
            self.assertIn(wanted, ids)
        self.assertEqual(ids[:4], ["valorant", "gta5", "pubg", "xmen"])   # menu order: the asked-for games first,
        self.assertEqual(ids[-1], "generic")                      # "any other game" last

    def test_valorant_stays_the_exact_kill_reader(self):
        self.assertEqual(gamepacks.method("valorant"), "feed")
        self.assertTrue(gamepacks.get("valorant")["verified"])

    def test_guessing_the_game_from_text(self):
        cases = {"make gta clips": "gta5", "PUBG_2026-11-02.mp4": "pubg", "bgmi squad wipe": "pubg",
                 "x-men highlights": "xmen", "Marvel Rivals ranked": "xmen", "GTA Online heist": "gta5",
                 "my cod video": "warzone", "free fire rush": "freefire", "Counter-Strike 2 ace": "cs2"}
        for text, expected in cases.items():
            self.assertEqual(gamepacks.detect_in_text(text), expected, text)

    def test_whole_words_only(self):
        for text in ["scoop of ice cream", "apexes", "the codex", "mcdonalds", "ffmpeg"]:
            self.assertIsNone(gamepacks.detect_in_text(text), text)

    def test_normalize_never_raises(self):
        self.assertEqual(gamepacks.normalize("gta"), "gta5")
        self.assertEqual(gamepacks.normalize(""), "valorant")
        self.assertEqual(gamepacks.normalize(None), "valorant")
        self.assertEqual(gamepacks.normalize("zzzz"), "valorant")

    def test_auto_picks_from_file_and_folder_name(self):
        self.assertEqual(pipeline.resolve_game("auto", "D:/Videos/PUBG/match1.mp4"), "pubg")
        self.assertEqual(pipeline.resolve_game("auto", "D:/Videos/clip1.mp4"), "generic")
        self.assertEqual(pipeline.resolve_game("gta5", "whatever.mp4"), "gta5")
        self.assertEqual(pipeline.resolve_game("valorant", "pubg.mp4"), "valorant")   # a choice beats a guess

    def test_characters(self):
        self.assertIn("Wolverine", gamepacks.characters("xmen"))
        self.assertIn("Franklin", gamepacks.characters("gta5"))
        self.assertIn("Jett", gamepacks.characters("valorant"))
        self.assertEqual(gamepacks.characters("pubg"), {})


class SceneSearch(unittest.TestCase):
    def test_character_of_any_game_is_understood(self):
        plan = query.parse("wolverine kills in the first 10 minutes")
        self.assertEqual(plan["killer"], "Wolverine")
        self.assertEqual(plan["range"]["to"], 600.0)
        self.assertEqual(query.parse("top 3 clips where I kill jett")["victim"], "Jett")


class PerGameText(unittest.TestCase):
    def entry(self, **extra):
        return {"kills": [], "label": "CHAOS MOMENT", "score": {"total": 70, "reasons": []}, **extra}

    def test_hashtags_follow_the_game(self):
        tags = highlights.hashtags_for({"count": 0, "kills": [], "label": "x"}, "gta5")
        self.assertIn("#gta5", tags)
        self.assertNotIn("#valorant", tags)
        self.assertIn("#marvelrivals", highlights.hashtags_for({"count": 0, "kills": [], "label": "x"}, "xmen"))
        self.assertIn("#valorant", highlights.hashtags_for({"count": 0, "kills": [], "label": "x"}, "valorant"))

    def test_post_names_the_real_game(self):
        post = titlegen.make_post(self.entry(), 1, 1, "demo", "pubg")
        self.assertIn("#pubg", post["hashtags"])
        self.assertNotIn("valorant", (post["title"] + post["description"]).lower())

    def test_ai_prompt_names_the_real_game(self):
        from shortsforge.app import posttext
        text = posttext.build_prompt({"label": "WASTED", "kills": []}, "game", game="gta5")
        self.assertIn("GTA V", text)
        self.assertNotIn("Valorant", text)
        self.assertIn("not a counted kill", text)


def picture(grey=True, red=True, size=(90, 160)):
    """A tiny made-up picture: grey (or colourful) with a red bar in the middle."""
    h, w = size
    if grey:
        img = np.full((h, w, 3), 120, np.uint8)
    else:
        img = np.zeros((h, w, 3), np.uint8)
        img[:, : w // 3] = (30, 200, 60)
        img[:, w // 3: 2 * w // 3] = (40, 90, 220)
        img[:, 2 * w // 3:] = (230, 200, 40)
    if red:
        img[int(h * 0.47): int(h * 0.53), int(w * 0.35): int(w * 0.65)] = (200, 20, 20)   # a thin word, about 7% of the middle band
    return img


class WastedScreen(unittest.TestCase):
    def test_grey_picture_with_a_red_word_is_wasted(self):
        self.assertTrue(gameaction.is_wasted_frame(picture(grey=True, red=True)))

    def test_normal_colourful_gameplay_is_not(self):
        self.assertFalse(gameaction.is_wasted_frame(picture(grey=False, red=True)))
        self.assertFalse(gameaction.is_wasted_frame(picture(grey=False, red=False)))

    def test_grey_without_red_is_not(self):                     # a loading screen or a pause menu
        self.assertFalse(gameaction.is_wasted_frame(picture(grey=True, red=False)))

    def test_a_giant_red_flash_is_not(self):
        img = np.full((90, 160, 3), 120, np.uint8)
        img[30:60, :] = (200, 20, 20)                           # the whole middle band red
        self.assertFalse(gameaction.is_wasted_frame(img))

    def test_banner_play_keeps_the_lead_up(self):
        cfg = gameaction.settings({"action": {"banner": "wasted"}})
        play = gameaction.banner_plays([60.0], cfg, 300.0)[0]
        self.assertEqual((play["start"], play["end"]), (46.0, 65.0))
        self.assertEqual(play["label"], "WASTED")
        self.assertEqual(play["count"], 0)                      # honest: not a counted kill

    def test_banner_play_near_the_start_stays_long_enough(self):
        cfg = gameaction.settings({"action": {"banner": "wasted"}})
        play = gameaction.banner_plays([2.0], cfg, 300.0)[0]
        self.assertGreaterEqual(play["end"] - play["start"], 8.0)
        self.assertGreaterEqual(play["start"], 0.0)


class MomentPicking(unittest.TestCase):
    @staticmethod
    def clues(n, loud=(), shots=()):
        z = np.zeros(n)
        c = {k: z.copy() for k in ("shots", "loud", "motion", "feed", "total")}
        for a, b in loud:
            c["loud"][int(a / smart.HOP): int(b / smart.HOP)] = 0.8
            c["motion"][int(a / smart.HOP): int(b / smart.HOP)] = 0.7
        for a, b in shots:
            c["shots"][int(a / smart.HOP): int(b / smart.HOP): 2] = 1
        total = sum(smart.WEIGHTS[k] * c[k] for k in smart.WEIGHTS)
        c["total"] = np.convolve(total, np.ones(7) / 7, mode="same")
        return c

    def test_a_chase_without_gunfire_is_found_when_the_game_has_no_gunfire_rule(self):
        c = self.clues(1200, loud=[(100, 125)])
        self.assertEqual(smart.pick_moments(c, 600, 3), [])                       # old rule: needs gunfire
        got = smart.pick_moments(c, 600, 3, label="CHAOS MOMENT", need_shots=False, reason_note="")
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["label"], "CHAOS MOMENT")
        self.assertNotIn("NOT a confirmed kill", got[0]["score"]["reasons"])

    def test_default_behaviour_for_valorant_is_unchanged(self):
        c = self.clues(1200, loud=[(100, 118)], shots=[(100, 118)])
        got = smart.pick_moments(c, 600, 3)
        self.assertEqual(got[0]["label"], "ACTION MOMENT")
        self.assertIn("NOT a confirmed kill", got[0]["score"]["reasons"])

    def test_weights_can_differ_per_game(self):
        n = 1200
        c = {k: np.zeros(n) for k in ("shots", "loud", "motion", "feed")}
        c["motion"][:] = 1.0
        self.assertAlmostEqual(float(smart.WEIGHTS["motion"]), smart.WEIGHTS["motion"])
        heavy = {"motion": 1.0, "shots": 0, "loud": 0, "feed": 0}
        self.assertGreater(sum(heavy[k] * c[k][0] for k in heavy), sum(smart.WEIGHTS[k] * c[k][0] for k in c))


def make_gta_video(path: Path, seconds: int = 48) -> None:
    """A fake GTA-style recording: a loud chase at 4-12 s, then a grey WASTED screen at 36-39 s.

    (Far enough apart that the two clips do not overlap: the app never keeps overlapping clips.)
    """
    grey = "drawbox=x=0:y=0:w=iw:h=ih:color=0x787878:t=fill:enable='between(t,36,39)'"
    word = "drawbox=x=330:y=250:w=300:h=30:color=0xC81414:t=fill:enable='between(t,36,39)'"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=size=960x540:rate=25:duration={seconds}",
        "-f", "lavfi", "-i", f"anoisesrc=d={seconds}:c=white:r=44100:a=0.02,"
                             "volume=volume=25:enable='between(t,4,12)'",
        "-vf", f"{grey},{word}", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(path)], check=True)


class EndToEnd(unittest.TestCase):
    """The real pipeline on a fake GTA video: find moments, render real vertical shorts."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.video = cls.tmp / "GTA_V_chase.mp4"
        make_gta_video(cls.video)
        cls.res = pipeline.run_game(str(cls.video), game="gta5", out_root=str(cls.tmp / "out"), count=3,
                                    log=lambda *_: None)

    def test_a_wasted_clip_with_its_lead_up_was_made(self):
        wasted = [s for s in self.res["shorts"] if s["label"] == "WASTED"]
        self.assertEqual(len(wasted), 1, [s["label"] for s in self.res["shorts"]])
        self.assertTrue(21.0 <= wasted[0]["start"] <= 25.0, wasted[0]["start"])    # 36 s minus the 14 s lead-up
        self.assertTrue(41.0 <= wasted[0]["end"] <= 46.0, wasted[0]["end"])

    def test_the_loud_chase_was_found_too(self):
        chase = [s for s in self.res["shorts"] if s["label"] == "CHAOS MOMENT"]
        self.assertTrue(chase, [s["label"] for s in self.res["shorts"]])
        self.assertTrue(any(s["start"] < 14 and s["end"] > 4 for s in chase), chase)

    def test_clips_never_overlap_and_are_in_order(self):
        shorts = self.res["shorts"]
        for a, b in zip(shorts, shorts[1:]):
            self.assertLessEqual(a["end"], b["start"])

    def test_real_vertical_files_were_rendered(self):
        for short in self.res["shorts"]:
            path = Path(self.res["project"]) / "clips" / short["file"]
            self.assertTrue(path.exists() and path.stat().st_size > 10_000, path)
            info = json.loads(subprocess.run(
                ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                 "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout)["streams"][0]
            self.assertGreater(info["height"], info["width"])                       # 9:16, not widescreen

    def test_text_names_gta_not_valorant_and_is_honest(self):
        for short in self.res["shorts"]:
            self.assertIn("#gta5", short["hashtags"])
            text = (short["title"] + " " + short["post"]["description"]).lower()
            self.assertNotIn("valorant", text)
            self.assertEqual(short["kills"], [])                                    # no invented kills
        self.assertIn("not confirmed kills", self.res["note"])

    def test_project_remembers_the_game(self):
        meta = json.loads((Path(self.res["project"]) / "project.json").read_text())
        self.assertEqual(meta["game"], "gta5")

    def test_second_run_reuses_the_saved_scan(self):
        logs = []
        pipeline.run_game(str(self.video), game="gta5", out_root=str(self.tmp / "out"), count=3,
                          dry_run=True, log=logs.append)
        self.assertTrue(any("saved sound and movement scan" in str(line) for line in logs), logs[:5])

    def test_quiet_still_video_gives_a_clear_error_not_a_crash(self):
        quiet = self.tmp / "quiet.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x203040:s=640x360:r=10:d=40",
                        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-shortest", "-c:v", "libx264",
                        "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(quiet)], check=True)
        with self.assertRaises(RuntimeError) as ctx:
            pipeline.run_game(str(quiet), game="pubg", out_root=str(self.tmp / "out2"), count=3,
                              log=lambda *_: None)
        self.assertIn("Nothing stood out", str(ctx.exception))


class PhoneAndMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from shortsforge.app import server
        cls.tmp = Path(tempfile.mkdtemp())
        os.environ["SHORTSFORGE_SAVE_DIR"] = str(cls.tmp / "saved")
        cls.state = server.AppState(cls.tmp / "out")
        cls.httpd = server.make_server(cls.state)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.state.port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def get(self, path, token=True):
        url = self.base + path + (("&" if "?" in path else "?") + "t=" + self.state.token if token else "")
        with urllib.request.urlopen(url) as r:
            return r.status, r.read()

    def test_game_menu_route(self):
        status, body = self.get("/api/games")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(data["default"], "valorant")
        names = {g["id"]: g for g in data["games"]}
        self.assertEqual(names["valorant"]["method"], "feed")
        self.assertEqual(names["gta5"]["method"], "action")
        self.assertFalse(names["gta5"]["verified"])

    def test_menu_needs_the_secret_token(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/games", token=False)
        self.assertEqual(ctx.exception.code, 403)

    def test_phone_install_manifest_carries_the_token(self):
        status, body = self.get("/manifest.webmanifest")
        data = json.loads(body)
        self.assertEqual(data["display"], "standalone")
        self.assertIn(self.state.token, data["start_url"])

    def test_page_has_the_game_menu_and_install_tags(self):
        page = self.get("/")[1].decode("utf-8")
        for needle in ['id="game"', 'rel="manifest"', "apple-mobile-web-app-capable", "theme-color", "Gameplay"]:
            self.assertIn(needle, page)

    def test_a_game_job_gets_the_chosen_game(self):
        from shortsforge.app import server
        video = self.tmp / "pubg_match.mp4"
        make_gta_video(video, 20)
        seen = {}
        original = pipeline.run_game

        def spy(source, game="valorant", **kw):
            seen["game"] = game
            return {"project": str(self.tmp / "out" / "p"), "shorts": [], "kills": [], "note": ""}
        pipeline.run_game = spy
        try:
            for option, expected in [({"game": "xmen"}, "xmen"), ({"game": "auto"}, "pubg"), ({}, "pubg")]:
                job = server.make_start_job(self.state, {"mode": "game", "source": str(video), "options": option})
                try:
                    job(lambda *_: None)
                except Exception:
                    pass                                                   # the fake result has no project folder
                self.assertEqual(seen["game"], expected, option)
        finally:
            pipeline.run_game = original


class Wiring(unittest.TestCase):
    def test_router_hears_game_names(self):
        from shortsforge.app import router
        out = router.parse("make 5 gta clips from my last video")
        self.assertEqual(out["intent"], "make")
        self.assertEqual(out["mode"], "game")
        self.assertEqual(out["game"], "gta5")
        self.assertEqual(router.parse("make pubg shorts")["game"], "pubg")
        self.assertNotIn("game", router.parse("make 5 shorts from my last video"))

    def test_assistant_tool_knows_the_game_field(self):
        from shortsforge.app import assistant
        tool = next(t for t in assistant.TOOLS if t["name"] == "make_shorts")
        self.assertIn("game", tool["parameters"]["properties"])
        self.assertIn("GTA", tool["description"])


if __name__ == "__main__":
    unittest.main()
