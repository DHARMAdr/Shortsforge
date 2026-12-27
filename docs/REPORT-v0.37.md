# ShortsForge v0.37.0 report (2026-12-27)

## What went wrong
In the installed app, every message to Forge failed with "cannot import name 'router'".
One line added in v0.35 only works on Python 3.12 or newer. The Windows app is built with Python 3.11, so the whole
command reader was left out of the app. Claude had tested with Python 3.13 and missed it, so both v0.35 and v0.36
were broken. The build's test step showed an error (step 7) but was set to carry on.
Merging the three assistant styles did not cause this.

## Fixed
- The broken line, so typed commands work again.
- Failed messages now stay on screen (the chat refresh used to wipe them, so it looked like nothing was sent).
- Microphone: if live typing gets a network error or hears nothing, it records and writes the words on your PC.
- The Windows and Mac builds now stop if any part of the app does not load or Forge cannot answer "go to clips".

## Tested on this side
- All 61 test files on Python 3.11. Two failed while running side by side and passed when run alone.
- The app's self-test: every part loads and Forge answers a typed command.
- In Chrome with a stand-in AI model: AI chat, an AI action (clear the timeline), offline commands, AI not running.
- In Chrome with a fake microphone: both fallback cases wrote the words and ran the command.

## Not tested
The packed Windows and Mac apps, your real microphone, your real AI model.

## What you need to do
1. https://github.com/DHARMAdr/Shortsforge -> Actions -> "Build Windows app" -> "Run workflow" (branch main).
2. For Mac: Actions -> "Build Mac app" -> "Run workflow".
3. Install the new version 0.37.0 over the old one.
4. Say "go to clips" by typing, then by voice.

## Phones
There is no Android or iPhone app. A phone can open the app running on your PC over the same Wi-Fi.

## AI model
Your settings use an OpenAI-style provider. Simple commands work without it. For free chat, that AI service
(for example Ollama on this PC) must be running.

The clip-making and kill-finding code was not changed.
