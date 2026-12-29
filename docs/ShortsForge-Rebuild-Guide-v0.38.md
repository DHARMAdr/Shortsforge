# ShortsForge - Rebuild Guide (v0.38.0)

Everything needed to understand, plan, and recreate ShortsForge: what it is, how it looks (screenshots), how it is built, the prompts to give an AI coding assistant phase by phase, the key code of the newest version verbatim, how to test, build and release it.

**Two files make the full recreation set** (keep them side by side with the `images/` folder):
1. This guide (plan, prompts, design, key code, tests, release).
2. `ShortsForge-Full-Source-v0.38.md` - the full text of every source file in the repo with a tiny extractor script. Running it re-creates the whole project folder. (Binary files - icons, ffmpeg, speech and AI models - are not text; `packaging/fetch_assets.py` downloads ffmpeg and models during the build.)

The live repository is https://github.com/DHARMAdr/Shortsforge (branch `main`). A single combined history lives in `PROJECT.md`.

## 1. What the app is
A Windows desktop app (Python backend + web page UI inside a WebView2 window) that turns long videos into vertical 9:16 shorts, with a multi-track video editor and a built-in assistant called **Forge** that can control the whole app by typing or speaking. It works offline (built-in model, local ffmpeg, local Whisper speech-to-text); a cloud AI (Claude) or a local server (Ollama / LM Studio) is optional.

Tabs: **Create** (make shorts) - **Clips** (preview and manage results) - **Find** (search videos) - **Teach** (learn/game packs) - **Editor** (timeline editor) - **Ask Forge** (chat) - **Activity** (jobs) - **Settings** (dialog).

![Create tab](images/g_create.png)
![Clips tab](images/g_clips.png)
![Editor tab](images/g_editor.png)
![Ask Forge tab](images/g_ask.png)
![Find tab](images/g_find.png)
![Teach tab](images/g_teach.png)
![Activity tab](images/g_activity.png)

## 2. Architecture (one picture in words)
```
Windows window (pywebview / WebView2)  --->  http://127.0.0.1:<port>/?t=<token>   (token-protected local server)
     static/index.html  (single page UI, all tabs, CSS themes)       static/editor.js (editor)      static/voice.js (microphone)
                                          |  JSON over HTTP  (header X-Token)
 shortsforge/app/server.py  (HTTP handler, rate limit, security headers, /api/chat, /api/voice, /api/settings ...)
     router.py     offline commands (regex intents, split of several commands)          assistant.py  tools + AI conversation
     voice.py      speech to text (faster-whisper, offline)                              settings.py   saved settings (keys masked)
     localai.py    built-in / local model helpers   companion.py goals, reminders, notes   fuzzy.py typo repair
 shortsforge/pipeline.py + algorithm files = the automatic clip maker  (NOT to be changed by UI work)
 shortsforge/editor.py   = export of the editor timeline (ffmpeg)
```
Security basics kept from v0.31: random per-run token, CSRF/origin checks, rate limiting, secure headers, masked API keys, settings file mode 600, restricted uploads, no secrets in git.

## 3. Design system (look and feel)
- Dark UI, panels separated by 1px lines, one accent colour (indigo/violet `#8b7bff` family), rounded 8-14px, 4/8px spacing.
- ONE form style for every dropdown, number box, text box and checkbox (same padding, 36px high, chevron arrow, 16px checkboxes) - see `v0.32 ONE look...` CSS block in `index.html`.
- Mic button states (appearance only), v0.38:

![Mic states](images/mic_states_strip.png)

| State | Look | Meaning |
|---|---|---|
| off | grey mic | not listening |
| listening | green ring + live bars (height = real mic level) | hearing you |
| processing | purple mic + spinning arc | Forge is thinking |
| speaking | blue ring + moving bars | Forge is talking (talk to interrupt) |
| error | red mic | permission or device problem |

- Forge dock (floating command bar, bottom): borderless mic and send arrow side by side:

![Dock](images/dock_listening.png)

- Settings > Assistant: "Which AI is working now" dropdown + Save, and "Voice language":

![Settings](images/settings_ai.png)

## 4. Step-by-step build prompts (give these to an AI coding assistant in order)
Always start with: *"Comment every code file in simple beginner English: why each part exists, how it works, how to improve it. Keep one PROJECT.md that records the whole history. Run tests before every push. Do not touch the automatic clip-making algorithm."*

1. **Skeleton:** "Create a Python 3.11 package `shortsforge` with a local HTTP server on 127.0.0.1 that serves a single-page UI and a JSON API protected by a random token passed in the `X-Token` header. Add rate limiting, security headers (CSP, nosniff, frame deny) and strict upload type/size limits."
2. **Clip maker:** "Add a pipeline that takes a long video, finds the best moments (audio energy, speech, scene change), cuts 9:16 vertical clips with ffmpeg, burns captions, and writes results to a save folder. Keep it deterministic and well tested."
3. **UI shell:** "One `index.html` with tabs Create, Clips, Find, Teach, Editor, Ask Forge, Activity and a Settings dialog. Dark theme, 1px panel lines, one shared style for all form controls."
4. **Editor:** "Multi-track timeline editor (video, picture, text, sound rows) with a preview monitor linked to the timeline, drag/drop to rows, a new-track bar + button, Properties tabs (Transform, Compose, Video, Audio, Speed, Properties, Export) and keyboard shortcuts (Space, Q, W, Ctrl+B). The monitor must always show the time you click. Export with ffmpeg even when the main track is hidden or empty."
5. **Forge offline brain:** "router.py parses plain commands with regex into intents; several commands in one sentence (`then`, `and`, `,`) run in order; unknown pieces are reported, not fatal. Add typo repair (`fuzzy.py`) and filler removal (uh, please, can you)."
6. **Forge AI:** "assistant.py exposes tools (open screens, press buttons, trim, export, goals, reminders, notes) to an AI chosen in Settings: Personal (built-in offline), Local (OpenAI-compatible server), Cloud (Claude with API key)."
7. **Voice:** "voice.js: one click turns the mic ON and it stays on across tabs until clicked off; live words appear in the text box while speaking; speaking again interrupts Forge; text is always shown and answers are read aloud. voice.py: faster-whisper with the language LOCKED (default English), vocabulary hint, drop unsure words, reject other-alphabet output."
8. **Mic look:** "Implement the Reusable Voice Assistant Button plan as appearance only: states off/listening/processing/speaking/error via `data-vstate`, real mic level `--lvl`, reduced motion support, aria labels."
9. **Clips tab:** "Only one preview video may play at a time (capture-phase `play` listener); skip the editor."
10. **Settings:** "Dropdown with Personal AI / Local AI / Cloud AI and a Save button; show which is working now; voice language dropdown."
11. **Packaging:** "PyInstaller spec + Inno Setup installer; GitHub Actions workflow `Build Windows app` that downloads ffmpeg, runs the safety tests with ffmpeg on PATH, builds Setup.exe and a portable zip, and uploads both."

## 5. Plan of the voice component (from the uploaded plan, reduced to what was built)
Layers: UI button (`index.html` CSS + `voice.js` state) - controller (`voice.js` hands-free loop) - providers (browser SpeechRecognition live, else MediaRecorder + `/api/voice`) - host adapter (`SF.send` -> `/api/chat`). One state at a time; every start has a stop path; old async results are ignored; turning off releases the microphone tracks. The plan's TypeScript package/adapter split was NOT built as a separate package (the app is plain JS); the boundaries are the same.

## 6. Key code of v0.38 (verbatim from the repo)
### 6.1 `shortsforge/app/voice.py` (speech to text with the accuracy fix)
```python
"""
voice.py - turns what you SAY into text (offline), for the microphone button.

WHY it exists:
    The window cannot use the browser's online speech service. The app already carries the
    Whisper speech model for captions, so we use it for your voice too. Nothing leaves your PC.

HOW it works:
    The window records the microphone and sends the sound here. We save it to a temporary file,
    run Whisper on the processor (reliable on every PC) and return the words. The model is
    loaded once and kept, so the second command is much faster.

HOW TO IMPROVE:
    - (v0.38 done) language is locked and chosen in Settings; see the ACCURACY FIX note below.
    - Use the graphics card once the NVIDIA libraries are bundled.
"""

import os
import tempfile
import threading
from pathlib import Path

from ..paths import bundled_model

MAX_AUDIO = 15 * 1024 * 1024            # bytes; several minutes of speech
_lock = threading.Lock()
_model = None

# ---------------------------------------------------------------------------------------------------------------
# v0.38 ACCURACY FIX (why your words came out as gibberish or Indonesian/Chinese)
# ROOT CAUSE: transcribe() was called with NO language, so Whisper had to GUESS the language from each short clip.
#   On 1-3 seconds of noisy speech the guess is often wrong (Indonesian, Chinese ...) and the rest is invented.
# FIX (all offline):
#   1. The language is LOCKED (English by default; chosen in Settings > Voice language; "auto" is still possible).
#   2. A short "vocabulary hint" (initial_prompt) tells Whisper the words Forge expects (editor, clips, trim ...).
#   3. Low-confidence parts (no speech, repeated loops, very unsure words) are thrown away instead of shown.
#   4. If the answer is mostly in another alphabet while English was locked, it is dropped (never "translated").
#   5. Partial (live) pass is fast (beam 1); the final pass is careful (beam 5, temperature fallback).
# HOW TO IMPROVE: use the "medium" model if the PC is fast; add your own words (project names) to HINT.
# ---------------------------------------------------------------------------------------------------------------
HINT = ("ShortsForge, Forge. Commands: open the editor, go to clips, go to create, open settings, make shorts, "
        "trim clip, split, zoom in, zoom out, play, pause, undo, export, add text, add music, "
        "find videos, remind me, show my goals, daily digest, plan my day.")
LANGS = {"en", "hi", "es", "fr", "de", "pt", "ar", "ta", "te", "bn", "mr", "gu", "ur", "ru", "ja", "ko", "zh", "id", "it", "tr"}


def clean_language(raw) -> str:
    """"en-IN" -> "en". Unknown or "auto" -> "" (let Whisper guess). Default is English."""
    code = str(raw or "en").strip().lower().split("-")[0].split("_")[0]
    if code in ("auto", "", "none"):
        return ""
    return code if code in LANGS else "en"


def _mostly_latin(text: str) -> bool:
    """True when most letters are A-Z / accented Latin. Used to reject Chinese/Thai/etc. when English is locked."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return True
    latin = sum(1 for c in letters if ord(c) < 0x250)
    return latin / len(letters) >= 0.7


def _load():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(bundled_model("small"), device="cpu", compute_type="int8")
    return _model


def _keep(segment) -> bool:
    """Drop parts Whisper itself is unsure about (these are the made-up words)."""
    if getattr(segment, "no_speech_prob", 0) > 0.6 and getattr(segment, "avg_logprob", 0) < -0.6:
        return False
    if getattr(segment, "avg_logprob", 0) < -1.4:
        return False
    if getattr(segment, "compression_ratio", 0) > 2.6:          # "the the the the ..." loops
        return False
    return True


def transcribe_audio(data: bytes, language: str = "en", partial: bool = False) -> str:
    """The words in a recording (webm, ogg, wav or mp4 sound). partial=True is the quick live pass."""
    if len(data) < 1000:
        raise ValueError("I heard nothing. Hold on a little longer and speak after pressing the mic.")
    if len(data) > MAX_AUDIO:
        raise ValueError("That recording is too long.")
    lang = clean_language(language)
    handle, name = tempfile.mkstemp(suffix=".webm", prefix="sf_voice_")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        with _lock:                                   # one recording at a time
            try:
                options = dict(
                    vad_filter=True, vad_parameters={"min_silence_duration_ms": 400, "speech_pad_ms": 200},
                    language=lang or None, beam_size=1 if partial else 5,
                    best_of=1 if partial else 3,
                    temperature=0.0 if partial else (0.0, 0.2, 0.4),
                    condition_on_previous_text=False, initial_prompt=HINT,
                    no_speech_threshold=0.5, log_prob_threshold=-1.2, compression_ratio_threshold=2.4)
                try:
                    segments, info = _load().transcribe(name, **options)
                except TypeError:                      # an older faster-whisper without some option: use the basics
                    for key in ("vad_parameters", "best_of", "no_speech_threshold", "log_prob_threshold",
                                "compression_ratio_threshold"):
                        options.pop(key, None)
                    segments, info = _load().transcribe(name, **options)
                text = " ".join(s.text.strip() for s in segments if _keep(s)).strip()
                if lang and not _mostly_latin(text) and lang in ("en", "es", "fr", "de", "pt", "it", "id", "tr"):
                    return ""                          # English locked but the result is another alphabet: reject
                return text
            except ImportError:
                raise ValueError("Voice typing needs the speech model, which this copy lacks.")
            except Exception as exc:                   # noqa: BLE001
                raise ValueError(f"Could not understand the recording ({exc}).")
    finally:
        Path(name).unlink(missing_ok=True)
```

### 6.2 `shortsforge/app/static/voice.js` (microphone, hands-free, live typing, mic states)
```javascript
/* voice.js - talk instead of typing (the microphone button in the chat).
   WHY: you asked to give commands by voice. The recording is turned into text on your PC
        (Whisper), so nothing is sent to the internet.
   HOW: record the microphone, stop after a short silence (or a second press), send the sound to
        /api/voice, put the words in the box and (optionally) send them.
   HOW TO IMPROVE: a push-to-talk keyboard shortcut; a wake word like "Hey Forge". */
(() => {
  const SF = window.SF, $ = s => document.querySelector(s);
  const mics = [$('#mic'), $('#dockMic')], state = $('#micState');
  // the words go to the command bar when it is showing, otherwise to the chat box
  const target = () => ($('#dock').hidden ? $('#chatInput') : $('#dockInput'));
  // v0.38 MIC LOOK (from "Reusable Voice Assistant Button" plan, appearance only). ONE state at a time:
  //   off | listening | processing | speaking | error   -> set as data-vstate on the mic buttons (CSS does the rest).
  // WHY: a plain square told you nothing. Now colour + icon + a word (for screen readers) all change together.
  // HOW: the buttons hold an icon, 2 rings and 5 bars. CSS draws them per state; --lvl (0..1) = real microphone level.
  // This code ONLY changes how the button looks. Recording / recognition below is untouched.
  // TO IMPROVE: drive the speaking bars from the speaker's real audio when a TTS engine that exposes it is added.
  const LABELS = { off: 'Microphone off. Click to turn on', listening: 'Listening. Click to turn off', processing: 'Understanding your command',
                   speaking: 'Forge is speaking. Talk to interrupt', error: 'Microphone problem. Click to try again' };
  let vstate = 'off', vtimer = 0;
  const bars = '<span class="vm-bars" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span><span class="vm-rings" aria-hidden="true"></span>';
  const setVState = (name, hold) => {
    clearTimeout(vtimer); vstate = name;
    mics.forEach(m => { m.dataset.vstate = name; m.setAttribute('aria-label', LABELS[name]); m.title = LABELS[name]; m.setAttribute('aria-pressed', name === 'listening' || name === 'speaking' ? 'true' : 'false'); });
    if (name === 'error') vtimer = setTimeout(() => setVState(hands ? 'listening' : 'off'), hold || 3500);
    if (name === 'off') setLevel(0);
  };
  const setLevel = v => mics.forEach(m => m.style.setProperty('--lvl', String(Math.max(0, Math.min(1, v)).toFixed(2))));
  const micText = t => {                                    // old calls: '■' = listening, anything else = off
    mics.forEach(m => { if (!m.querySelector('.vm-bars')) { m.innerHTML = '<span class="vm-ico">' + SF.icons.svg('mic') + '</span>' + bars; m.setAttribute('data-iconed', '1'); } });
    if (vstate === 'processing' || vstate === 'speaking' || vstate === 'error') { if (t !== '■') return; }
    setVState(t === '■' ? 'listening' : 'off');
  };
  // language you speak (Settings > Voice language). Locked on purpose: guessing the language caused the gibberish.
  const lang = () => store('sf-vlang') || 'en-IN';
  const langCode = () => (lang() === 'auto' ? '' : lang());
  let recorder = null, stream = null, audio = null, timer = 0;
  // v0.32 HANDS-FREE: one click turns the mic ON and it STAYS on (every tab) until you click it OFF.
  // WHY: it used to switch off after each command. HOW: `hands` remembers you want it on; after each sentence is
  //      sent (and after Forge has finished speaking) listening starts again by itself.
  // TO IMPROVE: a wake word ("Hey Forge") so it only reacts when called.
  let hands = false, again = 0;
  const showOn = () => mics.forEach(m => m.classList.toggle('live', hands));
  const listenAgain = () => {                              // wait while Forge talks, then listen again
    clearTimeout(again);
    again = setTimeout(() => {
      if (!hands || live || recorder) return;
      start();                                              // v0.33: listen even while Forge talks
    }, 500);
  };
  mics.forEach(m => { m.hidden = false; });
  micText('🎤');

  const say = text => {
    state.textContent = text; state.hidden = !text;
    const box = $('#dockReply');                                  // the command bar shows the state too
    if (!$('#dock').hidden && text) { box.textContent = text; box.hidden = false; }
  };
  const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } };
  for (const [id, key] of [['#vSend', 'sf-vsend'], ['#vSpeak', 'sf-vspeak']]) {
    const box = $(id), saved = store(key);
    if (saved !== null && saved !== undefined) box.checked = saved === '1'; else if (key === 'sf-vspeak') box.checked = true;   // v0.32: answers are read aloud by default (text is always shown too)
    box.addEventListener('change', () => { store(key, box.checked ? '1' : '0'); if (!box.checked && window.speechSynthesis) speechSynthesis.cancel(); });
  }

  // ---- live typing while you speak ----
  // WHY: you asked that words appear in the box AS you talk. HOW: the browser's SpeechRecognition (uses the internet in
  // Edge/Chrome) gives "interim" words every moment; we show them after the text that was already in the box.
  // If it is missing or fails (no internet, blocked), we fall back to the recorder below (Whisper on your PC).
  // HOW TO IMPROVE: pick the language from a setting; show interim words in grey.
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let live = null;
  // v0.37: inside the Windows app "live typing" often hears NOTHING (it needs Google's service and fails quietly).
  // HOW: a network error, or two tries with no words, switches to the recorder, which works on your PC without internet.
  let silentTries = 0;
  const useRecorder = () => { window.__sfLiveFailed = true; };
  function startLive() {
    if (!SR) return false;
    const input = target(), base = input.value ? input.value.replace(/\s+$/, '') + ' ' : '';
    let finalText = '', failed = false;
    live = new SR(); live.continuous = true; live.interimResults = true; live.lang = lang() === 'auto' ? (navigator.language || 'en-US') : lang();
    let got = false, watchdog = setTimeout(() => { if (!got && live) { useRecorder(); live.abort(); } }, 8000);
    live.onresult = e => {
      got = true; silentTries = 0;
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) { const r = e.results[i]; if (r.isFinal) finalText += r[0].transcript; else interim += r[0].transcript; }
      const heard = finalText + interim;
      if (talking()) {                                        // v0.33: you spoke over Forge
        if (SFSpeech.isEcho(heard, spoken)) { finalText = ''; return; }   // it only heard itself
        if (heard.trim().length >= 3 || SFSpeech.isStop(heard)) hush();      // v0.38: even one word interrupts Forge
        else return;
      }
      input.value = base + heard; input.dispatchEvent(new Event('input'));
    };
    live.onerror = e => {
      if (hands && (e.error === 'no-speech' || e.error === 'aborted')) return;   // quiet moment: onend restarts it
      failed = true; live = null; micText('🎤'); clearTimeout(watchdog);
      if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { hands = false; showOn(); say('Microphone blocked. Allow it in Windows Settings > Privacy > Microphone.'); setVState('error', 6000); return; }
      say('Live typing is not available (' + e.error + '). Recording instead.'); window.__sfLiveFailed = true;
      if (hands) setTimeout(start, 300); };
    live.onend = () => { clearTimeout(watchdog); if (failed) return; if (!got && ++silentTries >= 2) useRecorder(); live = null; micText(hands ? '■' : '🎤'); say(hands ? 'Mic is ON. Click it again to turn it off.' : ''); input.focus();
      const mine = input.value.slice(base.length).trim();
      if (mine && (hands || $('#vSend').checked)) { const text = input.value; setTimeout(() => { if (input.value === text) { input.value = ''; SF.send(text); } }, hands ? 200 : 900); }
      if (hands) listenAgain(); };
    try { live.start(); } catch (e) { live = null; return false; }
    micText('■'); say(hands ? 'Mic is ON: just talk. Click it again to turn it off.' : 'Listening... your words appear as you speak. Press ■ when done.');
    return true;
  }

  // v0.33: what Forge is saying now (to ignore its own voice) and a way to make it quiet.
  let spoken = '';
  const talking = () => !!(window.speechSynthesis && speechSynthesis.speaking);
  const hush = () => { if (window.speechSynthesis) speechSynthesis.cancel(); if (vstate === 'speaking') setVState(hands ? 'listening' : 'off'); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') hush(); });

  function stop() { if (live) { live.stop(); return; } if (recorder && recorder.state !== 'inactive') recorder.stop(); }

  async function start() {
    if (!window.__sfLiveFailed && startLive()) return;     // live typing first; recorder is the fallback
    if (!navigator.mediaDevices || !window.MediaRecorder) {
      say('This browser does not allow the microphone here (phones need a secure address). Use the microphone key on your phone keyboard instead.');
      return;
    }
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
    catch (e) {
      say(e.name === 'NotFoundError' ? 'No microphone was found.' : 'Microphone blocked. Press Allow when asked, and check Windows Settings > Privacy > Microphone.');
      setVState('error', 6000); hands = false; showOn(); return;
    }
    const chunks = [];
    // v0.38 LIVE TYPING OFFLINE: while you talk, the sound so far is sent every ~1.4 s for a quick pass and the words
    // appear in the box at once (then the careful final pass replaces them). Only one request at a time.
    const box = target(), baseText = box.value ? box.value.replace(/\s+$/, '') + ' ' : '';
    let partialTimer = 0, busy = false, seen = 0, active = true;
    recorder = new MediaRecorder(stream, MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? { mimeType: 'audio/webm;codecs=opus' } : undefined);
    recorder.ondataavailable = e => chunks.push(e.data);
    recorder.onstop = async () => {
      active = false; clearInterval(partialTimer); clearInterval(timer); setLevel(0); stream.getTracks().forEach(t => t.stop()); if (audio) audio.close();
      micText(hands ? '■' : '🎤'); recorder = null;
      say('Writing down what you said...');
      try {
        clearInterval(partialTimer); const res = await fetch('/api/voice?lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: new Blob(chunks) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        if (!data.text) { say(hands ? 'Mic is ON.' : 'I did not catch any words. Try again, a bit closer to the microphone.'); if (hands) listenAgain(); return; }
        if (talking() && SFSpeech.isEcho(data.text, spoken)) { if (hands) listenAgain(); return; }
        hush();
        say('');
        const input = target();
        input.value = baseText + data.text;                      // replaces the live (quick) text with the careful result
        input.dispatchEvent(new Event('input'));
        if (hands || $("#vSend").checked) { const text = input.value; setTimeout(() => { if (input.value === text) { input.value = ''; SF.send(text); } }, hands ? 200 : 900); } else input.focus();
        if (hands) listenAgain();   // the words stay visible in the box for a moment, then run
      } catch (e) { say(e.message); if (hands) listenAgain(); }
    };
    recorder.start(400);                                   // a piece every 0.4 s so we can send "the sound so far"
    micText('■');
    partialTimer = setInterval(async () => {
      if (busy || !active || chunks.length === seen || chunks.length < 3 || !recorder || recorder.state !== 'recording') return;
      busy = true; seen = chunks.length;
      try {
        const res = await fetch('/api/voice?partial=1&lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: new Blob(chunks.slice()) });
        const data = await res.json();
        if (active && recorder && data.text && !(talking() && SFSpeech.isEcho(data.text, spoken))) { box.value = baseText + data.text; box.dispatchEvent(new Event('input')); }
      } catch (e) { /* the final pass will report a real problem */ }
      busy = false;
    }, 1400);
    say('Listening... press ■ when you are done.');
    // stop by itself: 2 seconds of quiet after you have spoken, or 60 seconds in total
    audio = new AudioContext();
    const meter = audio.createAnalyser(); meter.fftSize = 1024;
    audio.createMediaStreamSource(stream).connect(meter);
    const samples = new Float32Array(meter.fftSize);
    let spoke = false, quiet = 0, total = 0, loud = 0, floor = 1;
    audio.resume().catch(() => {});
    timer = setInterval(() => {
      meter.getFloatTimeDomainData(samples);
      const level = Math.sqrt(samples.reduce((s, x) => s + x * x, 0) / samples.length);
      setLevel(Math.min(1, level * 6));                                   // the real microphone level drives the button animation
      // v0.33 BARGE-IN: while Forge talks, only a clearly louder, longer sound (you) counts and stops it.
      if (talking()) {
        loud = level > 0.04 ? loud + 1 : 0;
        if (loud < 2) return;
        hush(); spoke = true;
      }
      floor = Math.min(floor, level);                                   // the quietest moment = room noise
      if (level > Math.max(0.008, Math.min(0.025, floor * 3))) { spoke = true; quiet = 0; } else quiet += 0.2;
      total += 0.2;
      if ((spoke && quiet > (hands ? 1.2 : 2)) || total > 60) stop();
    }, 200);
  }
  mics.forEach(m => m.addEventListener('click', () => {
    if (hands) { hands = false; showOn(); clearTimeout(again); stop(); micText('🎤'); say(''); return; }   // click again = OFF
    hands = true; showOn(); start();
  }));

  // read answers aloud (uses the voices that come with Windows)
  addEventListener('sf:sending', () => { if (vstate !== 'error') setVState('processing'); });   // command sent, waiting for Forge
  addEventListener('sf:reply', e => {
    if (vstate === 'processing') setVState(hands ? 'listening' : 'off');
    if (!$('#vSpeak').checked || !window.speechSynthesis) return;
    speechSynthesis.cancel();
    spoken = SFSpeech.shortSpoken(e.detail);                 // v0.33: only the main point is read
    const u = new SpeechSynthesisUtterance(spoken);
    u.onstart = () => setVState('speaking');                 // switch to SPEAKING only when playback really begins
    u.onend = u.onerror = () => { if (vstate === 'speaking') setVState(hands ? 'listening' : 'off'); };
    speechSynthesis.speak(u);
  });
})();
```

### 6.3 `shortsforge/app/router.py` - several commands in one sentence
```python
_SEQ_WORDS.
# ---------------------------------------------------------------------------------------------------------------
_SEQ_WORDS = re.compile(r"\s*(?:[,;]\s*)?\b(?:and then|and after that|after that|afterwards|and next|then|next|and also|also)\b\s*|\s*;\s*", re.I)
_SOFT_WORDS = re.compile(r"\s*(?:,\s*and|,|\band\b)\s+", re.I)


_FILLER = re.compile(r"^(?:(?:uh+|um+|hmm+|okay|ok|so|hey forge|hi forge|forge|please|can you|could you|would you|i want you to|i need you to|i would like you to)[ ,]+)+", re.I)


def _clean_part(part: str) -> str:
    """Remove spoken fillers ("uh", "please", "can you") from the start of a piece."""
    return _FILLER.sub("", part.strip(" ,.;!?")).strip(" ,.;!?")


def _parse_piece(part: str):
    """One piece of a spoken sentence -> an intent, trying the cleaned and the typo-fixed wording."""
    for candidate in (part, _clean_part(part)):
        if candidate:
            found = parse(candidate)
            if found is not None:
                return found
    try:
        from . import fuzzy
        for variant in fuzzy.variants(_clean_part(part)):
            found = parse(variant)
            if found is not None:
                return found
    except Exception:                                   # noqa: BLE001  (fuzzy is only a helper)
        pass
    return None


def split_commands(text: str):
    """Return a list of pieces (2 or more) when the message holds several commands, else None.
    v0.38: a message with a clear "then / and then / ;" is split when AT LEAST HALF the pieces are known commands
    (the unknown ones are reported back instead of the whole message failing). A plain "and" / "," needs EVERY piece known."""
    raw = " ".join(str(text or "").split())
    if len(raw) < 6 or len(raw) > 600:
        return None
    for splitter, strict in ((_SEQ_WORDS, False), (_SOFT_WORDS, True)):
        parts = [p.strip(" ,.;!?") for p in splitter.split(raw)]
        parts = [p for p in parts if p]
        if len(parts) < 2 or len(parts) > 6:
            continue
        known = sum(1 for p in parts if _parse_piece(p) is not None)
        if known == len(parts) or (not strict and known >= 1 and known * 2 >= len(parts)) or (strict and known >= 2 and known >= len(parts) - 1):
            return parts
    return None


def parse_many(text: str):
    """Return a list of intents (one or more), or None when nothing is understood.
    Unknown pieces of a longer sentence become {"intent": "unknown", "text": piece}."""
    # v0.35: "make a routine called x: a then b" is ONE message. Never split it.
    routine = skills.request(text)
    if routine:
        return [routine]
    parts = split_commands(text)
    if parts is None:
        whole = parse(text)
        if whole is None:
            whole = _parse_piece(text)                  # fillers / typos in a single command
        return [whole] if whole is not None else None
    out = []
    for piece in parts:
        found = _parse_piece(piece)
        out.append(found if found is not None else {"intent": "unknown", "text": piece})
    return out


def execute_many(intents, toolbox, memory):
    """Run several intents in order. Joins the replies; stops after a part that fails to start."""
    replies, actions = [], []
    for number, intent in enumerate(intents, 1):
        if intent.get("intent") == "unknown":
            replies.append(f"{number}. I did not understand \"{intent['text']}\", so I skipped it.")
            continue
        reply, acts = execute(intent, toolbox, memory)
        actions.extend(acts)
        replies.append(f"{number}. {reply}" if len(intents) > 1 else reply)
    return "\n".join(replies), actions
```

### 6.4 Mic look CSS (inside `index.html`)
```css
<style id="v038-mic">
/* v0.38 MIC BUTTON LOOK (appearance only). States come from voice.js as data-vstate on #mic and #dockMic:
   off = grey, listening = green + rings + live bars, processing = purple spinning ring, speaking = blue pulsing bars,
   error = red. Colour is never the only signal: the icon/bars/ring shape and the label (aria-label) change too.
   --lvl (0..1) is the real microphone level. Only transform and opacity are animated (cheap, no layout jump). */
.mic { width: 40px; height: 40px; min-width: 40px; min-height: 40px; flex: none; padding: 0; border-radius: 50%; --c: #6b7280; position: relative; isolation: isolate; color: var(--c) !important; overflow: visible; }
.mic .vm-ico { display: grid; place-items: center; transition: opacity .2s, transform .2s; }
.mic .vm-ico svg { width: 20px; height: 20px; }
.mic .vm-bars { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 2px; opacity: 0; transition: opacity .2s; pointer-events: none; }
.mic .vm-bars i { width: 3px; height: 16px; border-radius: 2px; background: var(--c); transform: scaleY(.25); transform-origin: center; }
.mic .vm-rings { position: absolute; inset: 4px; border-radius: 50%; pointer-events: none; opacity: 0; z-index: -1; }
.mic[data-vstate="listening"] { --c: #12b981; }
.mic[data-vstate="processing"] { --c: #8b5cf6; }
.mic[data-vstate="speaking"] { --c: #159bd7; }
.mic[data-vstate="error"] { --c: #e05252; }
.mic[data-vstate="listening"] .vm-rings, .mic[data-vstate="speaking"] .vm-rings { opacity: 1; border: 2px solid var(--c); transform: scale(calc(1 + var(--lvl, 0) * .5)); box-shadow: 0 0 calc(6px + var(--lvl, 0) * 18px) var(--c); transition: transform .12s, box-shadow .12s; }
.mic[data-vstate="processing"] .vm-rings { opacity: 1; border: 2px solid transparent; border-top-color: var(--c); animation: vmspin .9s linear infinite; }
.mic[data-vstate="listening"] .vm-bars, .mic[data-vstate="speaking"] .vm-bars { opacity: 1; }
.mic[data-vstate="listening"] .vm-ico, .mic[data-vstate="speaking"] .vm-ico { opacity: 0; transform: scale(.7); }
.mic[data-vstate="listening"] .vm-bars i { transform: scaleY(calc(.25 + var(--lvl, 0) * (.6 + var(--k, 0) * .15))); transition: transform .08s; }
.mic .vm-bars i:nth-child(1) { --k: 1; } .mic .vm-bars i:nth-child(2) { --k: 3; } .mic .vm-bars i:nth-child(3) { --k: 5; } .mic .vm-bars i:nth-child(4) { --k: 3; } .mic .vm-bars i:nth-child(5) { --k: 1; }
.mic[data-vstate="speaking"] .vm-bars i { animation: vmtalk .8s ease-in-out infinite; }
.mic[data-vstate="speaking"] .vm-bars i:nth-child(2) { animation-delay: .1s; } .mic[data-vstate="speaking"] .vm-bars i:nth-child(3) { animation-delay: .2s; }
.mic[data-vstate="speaking"] .vm-bars i:nth-child(4) { animation-delay: .3s; } .mic[data-vstate="speaking"] .vm-bars i:nth-child(5) { animation-delay: .4s; }
.mic.live:not([data-vstate="processing"]):not([data-vstate="speaking"]):not([data-vstate="error"]) { background: color-mix(in srgb, #12b981 14%, transparent) !important; }
@keyframes vmspin { to { transform: rotate(360deg); } }
@keyframes vmtalk { 50% { transform: scaleY(1); } 0%, 100% { transform: scaleY(.3); } }
@media (prefers-reduced-motion: reduce) { .mic .vm-rings, .mic .vm-bars i { animation: none !important; transition: none !important; } }
```

### 6.5 One video at a time + Settings dropdown + voice language (inside `index.html`)
```html
/* v0.38 ONE VIDEO AT A TIME (Clips, Find, Teach, source preview).
   WHY: starting a second clip left the first one playing, so 20 clips could all play together.
   HOW: the "play" event does not bubble, but a CAPTURE listener on the document sees every video. When one starts,
        every other video outside the editor is paused. The editor is skipped on purpose: its monitor and its picture
        layers must play together. TO IMPROVE: also pause clip videos when you leave the Clips tab. */
document.addEventListener('play', e => {
  const now = e.target;
  if (!(now instanceof HTMLVideoElement) || now.closest('#view-editor')) return;
  document.querySelectorAll('video').forEach(v => { if (v !== now && !v.paused && !v.closest('#view-editor')) v.pause(); });
}, true);
```

### 6.6 Windows workflow (gate step with ffmpeg on PATH)
```yaml
# build-windows.yml - GitHub builds the standalone Windows app for you (free, in the cloud).
#
# WHY: the Windows .exe must be built on Windows. GitHub gives a free Windows machine, so you
#      do not need to install anything. Push your project, press one button, download the app.
# HOW: GitHub -> your repo -> "Actions" tab -> "Build Windows app" -> "Run workflow".
#      After ~20-30 minutes, open the finished run and download "ShortsForge-Windows" (zip) and,
#      if it was created, "ShortsForge-Setup" (installer). Pushing a tag like v0.3.0 also
#      publishes both files on the repo's "Releases" page.
# IMPROVE: add code signing, cache pip downloads, build a macOS version.

name: Build Windows app

on:
  workflow_dispatch:
  push:
    tags: ["v*"]

jobs:
  build:
    runs-on: windows-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Read the app version (so every file name carries it)
        id: ver
        shell: bash
        run: echo "v=$(python -c "import re;print(re.search(r'__version__ = .([0-9.]+).',open('shortsforge/__init__.py').read()).group(1))")" >> "$GITHUB_OUTPUT"

      - name: Install packages
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements-app.txt -r requirements-build.txt

      - name: Download ffmpeg, the speech model and the AI engine
        run: python packaging/fetch_assets.py --model small

      - name: Forge must work (STOPS the build if a file does not load or typed commands fail)
        run: |
          # v0.37.1 FIX: the tests need ffmpeg/ffprobe, which fetch_assets.py just downloaded into packaging\assets\bin.
          # Without this PATH line the check failed with "[WinError 2]" and the whole build stopped.
          $env:PATH = "$PWD\packaging\assets\bin;$env:PATH"
          $env:SHORTSFORGE_SAVE_DIR = "$env:RUNNER_TEMP\sf_save"
          python -m unittest tests.test_v037_build_safety tests.test_v036_forge tests.test_router -v

      - name: Run the tests (a failure here is reported but does not stop the build)
        continue-on-error: true
        run: |
          $env:PATH = "$PWD\packaging\assets\bin;$env:PATH"
          $env:SHORTSFORGE_SAVE_DIR = "$env:RUNNER_TEMP\sf_save"   # tests must not write into the real Videos folder
          python -m unittest discover tests -v

      - name: Pack the app
        run: pyinstaller packaging/ShortsForge.spec --noconfirm --distpath dist --workpath build_pyi

      - name: Add ffmpeg, the model and the AI engine next to the .exe
        run: |
          Copy-Item packaging\assets\bin dist\ShortsForge\bin -Recurse
          Copy-Item packaging\assets\llama dist\ShortsForge\llama -Recurse
          if (Test-Path packaging\assets\models) { Copy-Item packaging\assets\models dist\ShortsForge\models -Recurse }

      - name: Self-test the packed app (fails the build if something is missing inside it)
        run: |
          $p = Start-Process -FilePath "dist\ShortsForge\ShortsForge.exe" -ArgumentList "--selftest" -Wait -PassThru
          Get-Content "$env:USERPROFILE\Documents\ShortsForge\selftest.txt"
          if ($p.ExitCode -ne 0) { throw "Self-test failed" }

      - name: Test voice typing for real (Windows speaks a sentence, the packed app writes it down)
        run: |
          Add-Type -AssemblyName System.Speech
          $wav = "$env:RUNNER_TEMP\voice.wav"
          $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
          $s.SetOutputToWaveFile($wav)
          $s.Speak("Please make five shorts from my last video")
          $s.Dispose()
          $p = Start-Process -FilePath "dist\ShortsForge\ShortsForge.exe" -ArgumentList "--voicetest",$wav -Wait -PassThru
          if ($p.ExitCode -ne 0) { Get-Content "$env:USERPROFILE\Documents\ShortsForge\app.log"; throw "Voice test failed" }
          $text = Get-Content "$env:USERPROFILE\Documents\ShortsForge\voice.txt" -Raw
          Write-Host "Heard: $text"
          if ($text -notmatch "(?i)short") { throw "Voice test did not hear the sentence" }

      - name: Real window check (opens a real Windows window and presses the window buttons; information, does not stop the build)
        continue-on-error: true
        run: python packaging/test_window.py

      - name: Test the built-in AI for real (packed engine + a tiny model)
        run: python packaging/test_engine.py dist\ShortsForge\llama\llama-server.exe

      - name: Portable folder - pretend it was downloaded from the internet, then check the window part loads
        run: |
          Copy-Item packaging\Start-ShortsForge.bat dist\ShortsForge\
          Copy-Item packaging\PORTABLE-README.txt dist\ShortsForge\README-PORTABLE.txt
          # put the hidden "from the internet" tag on the files that matter for the window part
          # (tagging every one of thousands of files made this step take over 20 minutes)
          function Tag-Files {
            $root = "dist\ShortsForge"
            $files = @(Get-ChildItem $root -File -Exclude *.exe) + @(      # not the .exe: a tagged .exe opens a SmartScreen window that nobody can click on a server
              Get-ChildItem "$root\_internal" -File -Filter *.dll -ErrorAction SilentlyContinue)
            foreach ($d in "pythonnet", "clr_loader", "webview") {
              $files += @(Get-ChildItem "$root\_internal\$d" -Recurse -File -ErrorAction SilentlyContinue)
            }
            foreach ($f in $files) { Set-Content -Path $f.FullName -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3" }
            Write-Host "tagged $($files.Count) files"
          }
          function Run-Selftest {
            $info = New-Object System.Diagnostics.ProcessStartInfo
            $info.FileName = (Resolve-Path "dist\ShortsForge\ShortsForge.exe").Path
            $info.Arguments = "--selftest"
            $info.UseShellExecute = $false          # start it directly: no "Open File - Security Warning" window
            $p = [System.Diagnostics.Process]::Start($info)
            if (-not $p.WaitForExit(240000)) { $p.Kill(); throw "self-test did not finish in 4 minutes" }
            return $p.ExitCode
          }
          Tag-Files
          # 1) WITHOUT the app's own fix (information only - shows whether the tag really is the cause)
          $env:SF_NO_UNBLOCK = "1"
          try { $code = Run-Selftest } catch { $code = "timeout/error: $_" }
          Write-Host "WITHOUT unblock: exit code $code"; Get-Content "$env:USERPROFILE\Documents\ShortsForge\selftest.txt" | Select-String "pythonnet"
          Remove-Item Env:SF_NO_UNBLOCK
          Tag-Files
          # 2) WITH the app's fix: this one must pass
          $code = Run-Selftest
          Get-Content "$env:USERPROFILE\Documents\ShortsForge\selftest.txt" | Select-String "pythonnet"
          if ($code -ne 0) { throw "Portable folder check failed (tagged files)" }

      - name: Zip the app (the folder inside is named with the version too)
        run: |
          Move-Item dist\ShortsForge dist\ShortsForge-v${{ steps.ver.outputs.v }}
          Compress-Archive -Path dist\ShortsForge-v${{ steps.ver.outputs.v }} -DestinationPath ShortsForge-v${{ steps.ver.outputs.v }}-Windows.zip -CompressionLevel Fastest
          Move-Item dist\ShortsForge-v${{ steps.ver.outputs.v }} dist\ShortsForge

      - name: Build the installer (optional, uses Inno Setup)
        continue-on-error: true
        run: |
          choco install innosetup -y --no-progress
          & "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DAppVersion=${{ steps.ver.outputs.v }} packaging\installer.iss

      - name: Signing dry run (a throw-away certificate signs a COPY of the .exe, so the real signing commands are proven to work; information only)
        continue-on-error: true
        shell: pwsh
        run: |
          $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=ShortsForge dry run" -CertStoreLocation Cert:\CurrentUser\My
          $pw = ConvertTo-SecureString -String "dryrun" -Force -AsPlainText
          Export-PfxCertificate -Cert $cert -FilePath dry.pfx -Password $pw | Out-Null
          Copy-Item dist\ShortsForge\ShortsForge.exe dry-copy.exe
          $tool = (Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1).FullName
          & $tool sign /f dry.pfx /p dryrun /fd SHA256 dry-copy.exe
          if ($LASTEXITCODE -ne 0) { throw "signtool failed" }
          $sig = Get-AuthenticodeSignature dry-copy.exe
          Write-Host "signature: $($sig.Status) signer: $($sig.SignerCertificate.Subject)"
          if (-not $sig.SignerCertificate) { throw "the file was not signed" }
          Remove-Item dry.pfx, dry-copy.exe

      - name: Sign the files (only if you added the signing secrets, see packaging/SIGNING.md)
        if: ${{ env.SIGN_PFX_BASE64 != '' }}
        env:
          SIGN_PFX_BASE64: ${{ secrets.SIGN_PFX_BASE64 }}
          SIGN_PFX_PASSWORD: ${{ secrets.SIGN_PFX_PASSWORD }}
        run: |
          [IO.File]::WriteAllBytes("sign.pfx", [Convert]::FromBase64String($env:SIGN_PFX_BASE64))
          $tool = (Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" | Sort-Object FullName | Select-Object -Last 1).FullName
          & $tool sign /f sign.pfx /p $env:SIGN_PFX_PASSWORD /fd SHA256 /tr http://timestamp.digicert.com /td SHA256 dist\ShortsForge-v${{ steps.ver.outputs.v }}-Setup.exe dist\ShortsForge\ShortsForge.exe
          Remove-Item sign.pfx

      - name: Write the checksums (lets you check a download was not changed)
        shell: pwsh
        run: |
          Get-FileHash ShortsForge-v${{ steps.ver.outputs.v }}-Windows.zip -Algorithm SHA256 | ForEach-Object { "$($_.Hash.ToLower())  ShortsForge-v${{ steps.ver.outputs.v }}-Windows.zip" } | Out-File -Encoding ascii SHA256SUMS.txt
          if (Test-Path dist\ShortsForge-v${{ steps.ver.outputs.v }}-Setup.exe) { Get-FileHash dist\ShortsForge-v${{ steps.ver.outputs.v }}-Setup.exe -Algorithm SHA256 | ForEach-Object { "$($_.Hash.ToLower())  ShortsForge-v${{ steps.ver.outputs.v }}-Setup.exe" } | Out-File -Encoding ascii -Append SHA256SUMS.txt }

      - uses: actions/upload-artifact@v4
        with:
          name: ShortsForge-v${{ steps.ver.outputs.v }}-Windows
          path: |
            ShortsForge-v${{ steps.ver.outputs.v }}-Windows.zip
            SHA256SUMS.txt
          compression-level: 0

      - uses: actions/upload-artifact@v4
        if: always()
        continue-on-error: true
        with:
          name: ShortsForge-v${{ steps.ver.outputs.v }}-Setup
          path: dist/ShortsForge-v${{ steps.ver.outputs.v }}-Setup.exe
          compression-level: 0
          if-no-files-found: ignore

      - name: Publish on the Releases page (every build; a release download is a plain file, not a zip of a zip)
        uses: softprops/action-gh-release@v2
        with:
          tag_name: ${{ startsWith(github.ref, 'refs/tags/v') && github.ref_name || format('v{0}-build{1}', steps.ver.outputs.v, github.run_number) }}
          name: ShortsForge v${{ steps.ver.outputs.v }} (build ${{ github.run_number }})
          prerelease: ${{ !startsWith(github.ref, 'refs/tags/v') }}
          body: |
            ShortsForge v${{ steps.ver.outputs.v }}. Download the Setup file (installer) or the Windows zip (portable).
            If Chrome says the file is dangerous: that is because the file is new and not signed. Check it with SHA256SUMS.txt, then
            click the three dots next to the download and choose Keep. Steps: packaging/SIGNING.md
          files: |
            ShortsForge-v${{ steps.ver.outputs.v }}-Windows.zip
            dist/ShortsForge-v${{ steps.ver.outputs.v }}-Setup.exe
            SHA256SUMS.txt
```

## 7. Tests
Run from the repo root: `python -m pytest tests/test_v038.py tests/test_router.py tests/test_v0371_workflow.py -q`. Heavy render tests (`test_core.py`, `test_app.py`) take minutes; run them one file at a time. `tests/test_v038.py` uses a FAKE Whisper model so it needs no download.
Browser mock (Playwright, fake microphone): launch Chromium with `--use-fake-device-for-media-stream --use-fake-ui-for-media-stream`, intercept `**/api/voice*` to return partial then final text, assert `#mic[data-vstate]` goes off -> listening -> off, the box fills while recording, `lang=en-IN` is sent, only one `<video>` plays at a time, and `#activeAISave` stores the provider.

## 8. Build and release
`gh workflow run "Build Windows app" --ref main` then download from the run page (Artifacts) or the Releases page. Typical build: about 40 minutes. The first step that matters: "Forge must work" (tests with ffmpeg on PATH).

## 9. Known limits and next steps
- Real-voice accuracy depends on the Whisper model on your PC; try the `medium` model if the PC is fast and add your own words to `HINT` in `voice.py`.
- Wake word ("Hey Forge"), speaker-level output meter, and a proper packaged JS/TS voice component are future work.
- Ask-tab themes (Jarvis/Ultron) from v0.32 were removed in v0.36.
- Add Playwright tests to the repo so the browser checks run in CI.

## 10. Version history (headlines from PROJECT.md)
- v0.19.0 (2026-12-06, Linux sandbox):
- v0.17.0:
- v0.17.0 (2026-12-04) - the 23-point note.
- v0.17.1 (2026-12-04)
- v0.18.0 (2026-12-05)
- v0.19.0 (2026-12-06) - many games and the phone page.
- v0.18.1 (2026-12-05)
- v0.20.0 (2026-12-07, editor merge)
- v0.21.0 (2026-12-08, real apps for Windows, Mac and phone)
- v0.28.0 (2026-12-14, the "not done" list)
- v0.27.0 (2026-12-14, editor layout pass on top of v0.26 + preview + optional GPU)
- v0.29.0 (2026-12-15, editor layout/scroll pass + second-preview layout + Mingle)
- v0.29.1 (2026-12-16, timeline rows, Export title, Inspector, clipping, title bar, persistence, transitions)
- v0.29.2 (2026-12-16, Library grown from the Concat reference)
- v0.30.0 (2026-12-17, fix round after the user's report that earlier fixes "did not really work")
- v0.31.0 (2026-12-18, alignment + Forge companion skills + security hardening)
- v0.32.0 (2026-12-19, editor link + no-main-track export + Forge multi-command, always-on mic, personas, Ask themes)
- v0.37.1 (2026-12-28, build fix)
- v0.38.0 (2026-12-29, speech accuracy, live typing, mic look, one-video-at-a-time, choose the main AI)
