# ShortsForge v0.35.0: completion report (26 December 2026)

Repository: https://github.com/DHARMAdr/Shortsforge (branch `main`)

## 1. Where the app stands
The changes you asked for are in the code and pushed. **It has not yet been built or tried on a real Windows PC**,
so treat it as ready for your testing, not as a finished release. A few requests are only partly done (section 4).

## 2. What changed
| Version | Change |
|---|---|
| 0.33 | Forge understands more natural commands, can press menus and buttons, maximise the window, and be interrupted. Wider page layout. |
| 0.34 | Tidier Editor screen (icon sidebar, smaller buttons on narrow windows, no overlapping top bar). 56 Claude plugin skills in `.claude/skills` for work on the code. |
| 0.35 | The main video row keeps gaps. Forge routines. "How much disk space is left". |

### Gaps on the main row
- Delete, or drag a piece into free space: an empty space stays. It is black and silent in the video you export.
- Close one gap with its x button, or all of them with **Alt+C** or "close the gaps".
- **Shift+Delete** (or Track magnet ON) deletes and closes the space.
- Trimming a piece by its edge, and the Q and W keys, still close up as before.

### Routines
- "make a routine called focus: open the editor then close the gaps"
- "run routine focus", "list my routines", "delete routine focus"
- Built in: `morning`, `tidy edit`, `study`. Steps that delete or clear things are refused.

## 3. The repositories you sent
| Repository | Licence | Result |
|---|---|---|
| open-jarvis/openjarvis | Apache-2.0 | Its 20 skill files are copied to `third_party/openjarvis_skills/` for reference. They do not run here. The idea became routines. |
| AbuZar-Ansarii/Ultron | README says MIT; no licence file | One idea (a phrase that runs several actions), written again. |
| DHARMAdr/Personal-amuse-AI | Apache-2.0 | Nothing merged. It is a web agent that needs an OpenAI key and a PostgreSQL database. |
| DHARMAdr/Open-Generative-AI | MIT | Nothing merged. It is a studio for paid cloud image and video generation. |

You asked for all their skills and source files. I did not copy the full source: these are separate applications in
other languages and would not run inside ShortsForge. I also left out Ultron's self-rewriting code, network
scanning, camera and microphone watching, and PC control, which are risky in a video app.

## 4. Not done or not tested
- Windows build, installer, and the Windows window commands.
- Real microphone and speakers (saying "stop" while Forge talks).
- Voice control of every slider and drop-down list.
- Link / unlink clips, Razor mode, track Solo (from your editor documents).
- A complete redesign of every tab: layout was widened and tidied, not rebuilt from your HTML reference. The video
  preview is no bigger on small screens.
- Account-wide skill install: the plugin skills are in the repository only.

## 5. Tests
All 59 test files were run. Six failed in the parallel run: three passed when run alone, two checked old behaviour
and were updated, and one checked old wording (it already failed before today's work) and was updated.
The gap actions were clicked through in a browser with no page errors, and a test export with a gap was checked.
The kill-finding and clip-making files are unchanged.

## 6. How to install (Windows)
1. Open https://github.com/DHARMAdr/Shortsforge and sign in.
2. Go to **Actions**, then **Build Windows app**, then **Run workflow** (branch `main`).
3. Wait for it to finish. Every build is also published on the **Releases** page.
4. Download `ShortsForge-Setup` (installer) or `ShortsForge-Windows` (zip).
5. Run the installer, or unzip and start the app. The app is not code-signed, so if Windows warns you, choose
   **More info**, then **Run anyway** (only for the file you downloaded from your own repository).

Mac: run **Build Mac app** the same way. From source: `install_windows.bat` or `install_mac_linux.sh`.

## 7. What you should do next
1. Build and install it.
2. Check: find kills on a video you know; delete a middle piece and export; say "go to clips", "maximize the
   window", "stop"; make and run a routine.
3. Tell me what failed, with the exact words you said or a screenshot.

## 8. How to improve it
1. Fix what your Windows test finds.
2. Link / unlink, Razor and Solo in the editor.
3. Voice control for sliders and lists.
4. Rebuild the Editor layout from your HTML reference, with a larger preview.
5. Sign the Windows app (see `packaging/SIGNING.md`).

## 9. To continue with Claude
Give it `PROJECT.md`. It holds the plan, user guide, structure, history and a resume prompt.
