"""
gameaction.py - finds the best moments of a game video WITHOUT reading a kill feed.

WHY it exists:
    The kill-feed reader (killfeed.py) needs to know exactly how one game draws its kill list.
    That is tuned for Valorant only. For GTA, PUBG, X-Men / Marvel Rivals, Fortnite and the rest
    we need a method that does not depend on how the screen looks, so every game can make clips today.

HOW it works (all of it is measured, nothing is guessed by an AI):
    1. smart.py measures four clues every half second: sharp sounds (gunfire, hits), loudness,
       movement of the whole picture, and new text in the kill-feed corner.
    2. Each game has its own weights in its profile (games/<id>.json, key "action"). GTA cares about
       movement and loudness; a shooter cares about sharp gunfire sounds.
    3. Screen events can add moments. GTA's death screen (a grey picture with a big red WASTED)
       is found by colour, and is a favourite for funny fail clips ("banner": "wasted").
    4. The best windows that do not overlap become the clips. They are labelled honestly
       (FIREFIGHT, CHAOS MOMENT, WASTED ...), never "KILL", because nothing here proves a kill.
    The slow measuring step is saved in the project's work folder, so a second run is fast.

HONEST LIMITS:
    - It measures excitement, not meaning. A loud menu, a long cutscene or a celebration can score high.
    - The WASTED finder was tested on drawn pictures only, not on real GTA footage.
    - The numbers in each game's profile are starting values, not tuned on real recordings.

HOW TO IMPROVE:
    - Tune games/<id>.json "action" weights on your own recordings (watch which clips you delete).
    - Add more screen events: PUBG "winner" banner, Fortnite "victory", GTA "mission passed".
    - Learn the weights from the clips the user keeps.
"""

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from . import highlights, progress, smart
from .killfeed import rgb_to_hsv

# Used when a profile has no "action" block, or leaves a value out.
DEFAULTS = {
    "window": 18.0,                 # seconds of every clip
    "label": "ACTION MOMENT",       # the name shown on the clip
    "need_shots": False,            # True = a clip must contain gunfire-like sounds
    "banner": None,                 # a screen event to look for: "wasted" (GTA death screen) or None
    "banner_label": "WASTED",
    "banner_before": 14.0,          # seconds kept BEFORE the event (what led to it)
    "banner_after": 5.0,            # seconds kept after it
    "banner_score": 85.0,           # banner clips rank high: funny fails get replayed
}
BANNER_FPS = 4                      # pictures per second for the screen-event scan
BANNER_W, BANNER_H = 160, 90        # tiny pictures are enough to see a big grey/red screen
MEASURE_VERSION = 1                 # raise this when the way of measuring changes (drops old caches)


def settings(gp: dict) -> dict:
    """The profile's "action" block with the defaults filled in."""
    return {**DEFAULTS, **(gp.get("action") or {})}


# ---------------------------------------------------------------------------
# Screen event: GTA's WASTED screen
# ---------------------------------------------------------------------------
def is_wasted_frame(rgb) -> bool:
    """True for a picture that looks like GTA's death screen.

    HOW: the picture turns almost grey (little colour anywhere), but a big red word sits in the
         middle. So: most pixels are grey AND a small share of the centre band is strong red.
    HOW TO IMPROVE: read the word with OCR, or compare with a saved picture of the real screen.
    """
    hue, sat, val = rgb_to_hsv(rgb)
    grey_share = float((sat < 0.15).mean())
    height, width = sat.shape
    ys, xs = slice(int(height * 0.35), int(height * 0.65)), slice(int(width * 0.2), int(width * 0.8))
    red = ((hue[ys, xs] < 15) | (hue[ys, xs] > 345)) & (sat[ys, xs] > 0.55) & (val[ys, xs] > 0.35)
    return grey_share > 0.75 and 0.004 <= float(red.mean()) <= 0.20


BANNER_TESTS = {"wasted": is_wasted_frame}


def _small_frames(video):
    """Yield tiny RGB pictures of the whole screen, BANNER_FPS per second (ffmpeg does the shrinking)."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-an", "-sn",
           "-vf", f"fps={BANNER_FPS},scale={BANNER_W}:{BANNER_H}:flags=area",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = BANNER_W * BANNER_H * 3
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield np.frombuffer(buf, dtype=np.uint8).reshape(BANNER_H, BANNER_W, 3)
    finally:
        proc.kill()                                  # always stop ffmpeg, even on errors
        proc.wait()
        proc.stdout.close()


def banner_times(video, kind: str, log=print) -> list:
    """Start times (seconds) of every screen event of this kind. A run of 2+ pictures counts once."""
    test = BANNER_TESTS.get(kind)
    if test is None:
        return []
    hits = []
    for i, frame in enumerate(_small_frames(video)):
        if i % 100 == 0:
            progress.checkpoint()                    # honour Cancel / Pause
        if test(frame):
            hits.append(i / BANNER_FPS)
    events, run = [], []
    for t in hits:                                   # pictures closer than 1 s belong to one run
        if run and t - run[-1] > 1.0:
            events.append(run)
            run = []
        run.append(t)
    if run:
        events.append(run)
    events = [r for r in events if len(r) >= 2]      # one single picture is probably noise
    starts = []
    for r in events:                                 # two runs less than 6 s apart are one death
        if starts and r[0] - starts[-1] < 6.0:
            continue
        starts.append(r[0])
    log(f"Found {len(starts)} '{kind}' screen(s).")
    return starts


# ---------------------------------------------------------------------------
# The clues, with a cache
# ---------------------------------------------------------------------------
def _signature(gp: dict, cfg: dict, info: dict) -> str:
    payload = {"roi": gp.get("roi"), "weights": (gp.get("action") or {}).get("weights"),
               "banner": cfg.get("banner"), "v": MEASURE_VERSION,
               "video": [info.get("width"), info.get("height"), round(float(info.get("duration", 0)), 1)]}
    return hashlib.md5(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _measure(video, info: dict, gp: dict, cfg: dict, work, log):
    """(clues, banner_times), from the cache in `work` when nothing changed."""
    cache = Path(work) / "action_clues.json" if work else None
    signature = _signature(gp, cfg, info)
    if cache and cache.exists():
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
            if data.get("signature") == signature:
                log("Using the saved sound and movement scan.")
                return {k: np.asarray(v, dtype=float) for k, v in data["clues"].items()}, data["banners"]
        except (OSError, ValueError, KeyError):
            pass                                     # a damaged cache is simply measured again
    weights = (gp.get("action") or {}).get("weights")
    use_feed = gp.get("roi") if (weights or {}).get("feed", smart.WEIGHTS["feed"]) > 0 else None
    with progress.span(0.0, 0.8, "Listening and watching for action"):
        clues = smart.excitement(Path(video), info["duration"], use_feed, log=log, weights=weights)
    banners = []
    if cfg.get("banner"):
        log(f"Looking for the '{cfg['banner']}' screen ...")
        with progress.span(0.8, 1.0, "Looking for screen events"):
            banners = banner_times(video, cfg["banner"], log=log)
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"signature": signature, "banners": banners,
                                     "clues": {k: [round(float(x), 4) for x in v] for k, v in clues.items()}}),
                         encoding="utf-8")
    return clues, banners


def banner_plays(times: list, cfg: dict, duration: float) -> list:
    """One play per screen event, with the lead-up before it (same shape as highlights.py plays)."""
    plays = []
    for t in times:
        start = max(0.0, t - cfg["banner_before"])
        end = min(duration, t + cfg["banner_after"])
        if end - start < 8.0:                        # keep very early / very late events long enough
            end = min(duration, start + 8.0)
            start = max(0.0, end - 8.0)
        score = float(cfg["banner_score"])
        plays.append({"kills": [], "count": 0, "start": start, "end": end, "label": cfg["banner_label"],
                      "score": {"total": score, "base": score, "speed": 0, "energy": 0,
                                "reasons": [f"{cfg['banner_label']} screen found at {t:.0f}s",
                                            "the moments before it are the story"]}})
    return plays


# ---------------------------------------------------------------------------
# The whole job
# ---------------------------------------------------------------------------
def find(video, info: dict, gp: dict, count: int, work=None, log=print) -> list:
    """The best `count` moments as plays, in video order. May return fewer (or none) on a quiet video."""
    cfg = settings(gp)
    clues, banners = _measure(video, info, gp, cfg, work, log)
    duration = info["duration"]
    plays = smart.pick_moments(clues, duration, count, length=float(cfg["window"]), label=cfg["label"],
                               need_shots=bool(cfg["need_shots"]), reason_note="")
    plays += banner_plays(banners, cfg, duration)
    for p in plays:                                  # the app's own word for the clue behind each play
        p["score"]["reasons"] = list(p["score"].get("reasons") or [])
    return highlights.select_plays(plays, count, 0)


def explain(gp: dict) -> str:
    """One honest sentence for the screen and the report."""
    cfg = settings(gp)
    extra = f" and the {cfg['banner'].upper()} screen" if cfg.get("banner") else ""
    return (f"No kill reader is tuned for this game, so the clips are the most intense moments found from "
            f"sound, movement{extra}. They are not confirmed kills. Teach the app your name for exact kills.")
