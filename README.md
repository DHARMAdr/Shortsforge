# ShortsForge

Turns long videos into vertical shorts (YouTube Shorts / Instagram Reels / TikTok) on **your own PC**.
No cloud needed, no subscription.

- **Talking videos** (podcasts, vlogs, talks): finds the best sentences, follows the face, adds captions.
- **Gameplay**: finds the best moments and cuts them as 9:16 shorts.
  - **Valorant**: reads the kill list on screen, so kills are exact.
  - **GTA V / GTA Online, PUBG / BGMI, X-Men / Marvel Rivals, Fortnite, Apex Legends, Counter-Strike 2,
    Call of Duty / Warzone, Free Fire, Overwatch 2, Minecraft and any other game**: finds the most intense
    moments from sound, movement and screen events (GTA's WASTED screen). These are *not* confirmed kills.
    Teach the app your name (Teach tab) to get exact kills.
- **Editor**: CapCut-style timeline, effects, captions, background removal, text to speech.
- **Forge**: an assistant that controls the whole app ("make 5 gta clips from my last video").
- **Phone**: turn on phone access in Settings, scan the QR code, and use the app from your phone on the same
  Wi-Fi (upload a video, pick the game, watch and download the shorts). Use "Add to Home screen" to install it
  like an app.

**Everything about the project (plan, user guide, how it works, tests, history) is in [PROJECT.md](PROJECT.md).**
Give that file to Claude to continue improving the project.

## Get the app
- **Windows**: GitHub -> Actions -> "Build Windows app" -> Run workflow -> download `ShortsForge-Setup` (installer) or `ShortsForge-Windows` (zip). Or open **Releases** (every build is published there). The installer is not code-signed, so Windows SmartScreen may warn: **More info -> Run anyway**.
- **Mac (Apple chip)**: Actions -> "Build Mac app" -> Run workflow -> download `ShortsForge-Mac`, unzip, right-click `ShortsForge.app` -> Open (first time only).
- **Phone**: install the app on the computer, open Settings -> Phone access, scan the QR code with the phone camera, then "Add to Home screen".
- How the Valorant kill finder works: [docs/VALORANT-KILL-ALGORITHM.md](docs/VALORANT-KILL-ALGORITHM.md).

Only use videos you own or may reuse.
