# How ShortsForge finds your kills in Valorant (the "secret core")

This is the exact method used by the app. Nothing here is secret or AI-guessed: it is plain
image measuring that you can read, run and change. It was tuned on real Valorant footage; the
other games use a different, weaker method (see the end).

## The idea in one paragraph
Every kill adds a line to the **kill feed** (top-right of the screen). Valorant draws a thin pale
**frame** around the lines where YOU got the kill, with a yellow end near your portrait. So the app
watches only that corner, counts "my kill" lines 8 times a second, and every time the count goes UP
a kill happened. Close kills become one play (double, triple, ace), plays are scored and the best are cut.

## The files (read in this order)
| File | What it does |
|---|---|
| `shortsforge/games/valorant.json` | All the numbers: where the feed is, colours, thresholds, clip lengths, score table |
| `shortsforge/picture.py` | Finds the real game picture (ignores black borders) so "top-right" is measured correctly |
| `shortsforge/killfeed.py` | **The core.** Scans the video, finds my-kill lines, turns count changes into kill times |
| `shortsforge/highlights.py` | Groups kill times into plays, scores them, picks the best non-overlapping ones |
| `shortsforge/pipeline.py` (`run_game`) | Glues it together and renders the 9:16 clips |
| `shortsforge/namefeed.py` + `teach.py` | Optional "teach it my name" mode: matches a picture of your name instead of colours |
| `shortsforge/calibrate.py` | Tool to see what the detector sees on one frame and fix the settings |
| `shortsforge/smart.py` | Sound/loudness/motion clues (adds an energy bonus to the score; fallback when no kill is found) |

## Step by step (killfeed.py)
1. **Crop and sample.** `scan_frames()` asks ffmpeg to crop the feed area (`roi` = right 40 %, top 3-45 % of the game picture), take `scan_fps` = 8 pictures per second and shrink them to 400x320. ffmpeg does the slow work; Python gets raw pixels.
2. **Thin bright lines.** `thin_bright_lines()` marks pixels brighter than the pixel a few rows above AND below them (`line_value` 0.6, `line_contrast` 0.08). These are the frame edges.
3. **Long edges.** `longest_run()` finds long horizontal stretches of such pixels on each scan-line (at least 1.6 row-heights long, small holes of 4 px allowed).
4. **Pair top + bottom.** `find_outline_rows()` pairs a top edge with a bottom edge about one row (40 px at 1080p, scaled to the video size) lower that starts and ends in the same place.
5. **Check it is MY line, not a wall or menu.** A pair is kept only if all three hold:
   - the left end is **yellow** (hue 35-72, saturation >= 0.25, brightness >= 0.45) in at least 3 % of that area (`min_start_fill`);
   - the line has the **team bar colour** (hue 140-190, teal) in at least 12 % (`min_bar_fill`);
   - the right end of the area is coloured (the feed is right-aligned) (`min_edge_colour`).
6. **Count per picture.** Number of kept pairs = how many "my kill" lines are on screen (capped at `max_rows` = 8).
7. **Smooth.** `smooth_counts()` takes the median of 3 neighbours, so one noisy picture cannot fake a kill.
8. **Rising edge = kill.** `counts_to_kill_times()`: every time the smoothed count goes up, that many kills happened at that time.
9. **Cache.** The result is saved in `work/killfeed.json` with a fingerprint of the settings and video, so a re-run is instant and changed settings re-scan automatically.

## From kills to clips (highlights.py)
- **Group:** a kill within `chain_gap` = 8 s of the previous one joins the same play.
- **Cut:** start = first kill - `pre_roll` 4 s, end = last kill + `post_roll` 2.5 s; at least 8 s, at most 58 s.
- **Label:** 1 KILL, DOUBLE, TRIPLE, QUADRA, ACE.
- **Score (max 100):** base 30/55/72/88/100 by kill count + up to 10 for a fast chain + up to 10 for loud audio.
- **Select:** best N plays that do not overlap, shown in video order.

## Honest limits
- Tuned on real footage but colours/area depend on HUD scale, colour-blind mode and game updates. If it misses kills, run `python -m shortsforge calibrate "video.mp4" --time 123` or use the Teach tab.
- If one feed row disappears in the same 1/8 s that another appears, one kill can be missed.
- It cannot tell a kill from an assist if both are framed the same way.

## Other games (GTA, PUBG, X-Men ...)
They do NOT have a kill-feed rule yet. `shortsforge/gameaction.py` finds intense moments from sound, loudness, movement and screen events (GTA's WASTED screen) and labels them FIREFIGHT / CHAOS MOMENT / WASTED, never "kill". These numbers are starting values, not tuned on real recordings.

## How to improve
Track each row by colour so a swap never hides a kill; read the victim name; add the kill-confirm sound as a second clue; for a new game, copy `games/generic.json`, tune `roi` and colours with `calibrate`, set `"method": "feed"` and `"verified": true` only after testing on real footage.
