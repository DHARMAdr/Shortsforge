# ShortsForge v0.36.0 report (2026-12-27)

## Problem
Typed commands were not understood. The built-in reader missed 55 of 86 everyday phrases, and without an AI
connected those were refused.

## Fixed
- Everyday commands work offline (new `shortsforge/app/commandbook.py`).
- One Forge: the Classic / Jarvis / Ultron style box is gone.
- Undo and redo from chat take back the right step.
- Forge says "Nothing changed" instead of claiming a split or delete that did not happen.
- A message that is not understood now comes with three things you can try.

## Commands to try
add a video, play, pause, split here, delete this, delete the last part, undo, add text hello, add captions,
add music, mute, speed it up, make it vertical, zoom in, export, go to clips, go back, dark mode, maximize.

## Tested
All 60 test files: 477 passed, 4 skipped. The app was driven in Chrome by typing commands.
Not tested: the Windows build, the microphone, any online AI.

## Not done
- Open-ended requests in your own words still need an AI connected in Settings.
- Screenshots are not supported; video links go into the Create box.
- The other projects' full source is not copied in. It is written for different systems; only ideas were rebuilt.

## How to get it
On GitHub: Actions, "build-windows", "Run workflow". Then download the new release and install it over the old one.

The clip-making and kill-finding code was not changed.
