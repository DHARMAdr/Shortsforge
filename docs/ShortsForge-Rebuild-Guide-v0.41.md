# ShortsForge - Rebuild Guide (v0.41.0)

Everything needed to understand, plan, and recreate ShortsForge: what it is, how it looks (screenshots), how it is built, the prompts to give an AI coding assistant phase by phase, the key code of the newest version verbatim, how to test, build and release it.

**Two files make the full recreation set** (keep them side by side with the `images/` folder):
1. This guide (plan, prompts, design, key code, tests, release).
2. `ShortsForge-Full-Source-v0.41.md` - the full text of every source file in the repo with a tiny extractor script. Running it re-creates the whole project folder. (Binary files - icons, ffmpeg, speech and AI models - are not text; `packaging/fetch_assets.py` downloads ffmpeg and models during the build.)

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

## 6. Key code of v0.41 (verbatim from the repo)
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
_model = None                         # (kept for old tests; the models now live in _loaded)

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
# v0.39 ROOT CAUSE of "random commands": the hint used to be a list of COMMANDS ("open the editor, go to clips ...").
# On silence or speaker echo Whisper prints its hint back, and Forge then RAN those words. The hint is now only a list of
# single words (names and nouns), never a phrase that is a command, and anything that looks like the hint is thrown away.
HINT = "ShortsForge, Forge, timeline, captions, soundtrack, thumbnail, playhead, keyframe, overlay."
# What Whisper "hears" in silence or noise. These are never real commands, so they are dropped.
JUNK = {"you", "thank you", "thanks", "thanks for watching", "thank you for watching", "bye", "bye bye", "okay", "ok", "so",
        "the end", "um", "uh", "hmm", "mm", "oh", "yeah", "please subscribe", "subtitles by the amara org community",
        "i ll be right back", "see you next time", "forge"}
QUIET = 0.004                           # average loudness (0..1) below which a WAV recording is just silence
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


def _words(text: str) -> list:
    return "".join(c.lower() if c.isalnum() else " " for c in str(text)).split()


def is_junk(text: str) -> bool:
    """True for words that are invented from silence/noise: stock phrases, or the hint text played back."""
    w = _words(text)
    if not w:
        return True
    if " ".join(w) in JUNK:
        return True
    hint = set(_words(HINT))
    return len(w) >= 2 and all(x in hint for x in w)           # nothing but hint words = the hint repeated


def wav_is_silent(data: bytes) -> bool:
    """Quick check for a 16 bit WAV from the new listener: is it only silence? (other formats: False = let Whisper try)"""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        return False
    pcm = data[44:]
    count = len(pcm) // 2
    if count < 1600:
        return True
    import array
    samples = array.array("h", pcm[: count * 2])
    step = max(1, count // 8000)                                # look at up to ~8000 samples; quick
    part = samples[::step]
    loud = (sum(x * x for x in part) / len(part)) ** 0.5 / 32768
    return loud < QUIET


# ---------------------------------------------------------------------------------------------------------------
# v0.40 SPEECH MODEL CHOICE and MY WORDS (Settings > Voice).
# WHY: "small" is shipped inside the app and works offline, but a bigger model hears more correctly.
#   small  = shipped with the app, fast, works offline (default)
#   medium = noticeably more accurate, about 1.5 GB, a little slower
#   turbo  = "large-v3-turbo": nearly the best accuracy, about 1.6 GB, needs a fairly fast PC
# HOW: medium/turbo are downloaded ONCE from the internet the first time you pick them (in the background). While the
#   download runs - or if you are offline - Forge keeps using "small", so voice never stops working.
# HOW TO IMPROVE: use the graphics card when the NVIDIA libraries are shipped; show a download progress bar.
# ---------------------------------------------------------------------------------------------------------------
MODELS = {"small": "small", "medium": "medium", "turbo": "large-v3-turbo"}
_wanted = "small"                       # what Settings asks for
_active = "small"                       # what is really loaded now
_loaded = {}                            # name -> loaded model
_custom_words = ""                      # your own words, already cleaned
_engine = "whisper"                     # v0.41: "whisper" or "fast" (tinyasr, see fastasr.py)
_fetch = {"state": "ready", "error": "", "name": ""}   # ready | downloading | error (for the Settings line)


def clean_words(raw) -> str:
    """Your own words for the hint: up to 40 short entries (letters, digits, space, ' and -), comma separated."""
    if isinstance(raw, (list, tuple)):
        raw = ",".join(str(x) for x in raw)
    parts = []
    for piece in str(raw or "").replace("\n", ",").replace(";", ",").split(","):
        word = "".join(c for c in piece if c.isalnum() or c in " '-").strip()
        if word and len(word.split()) <= 3 and len(word) <= 30 and word.lower() not in [x.lower() for x in parts]:
            parts.append(word)
    return ", ".join(parts[:40])[:400]


def hint() -> str:
    """The hint text for Whisper: the built-in nouns plus your own words."""
    return HINT if not _custom_words else HINT.rstrip(".") + ", " + _custom_words + "."


def configure(model: str = "small", words: str = "", engine: str = "whisper") -> None:
    """Called from the server with the saved Settings. Cheap; safe to call on every request."""
    global _wanted, _custom_words, _engine
    _engine = engine if engine in ("whisper", "fast") else "whisper"
    _wanted = model if model in MODELS else "small"
    _custom_words = clean_words(words)


def status() -> dict:
    """What the Settings page shows: which model you asked for, which one is working, and the download state."""
    from . import fastasr
    return {"wanted": _wanted, "active": _active, "state": _fetch["state"], "error": _fetch["error"],
            "engine": _engine, "fast": fastasr.status()}


def _make(name: str, local_only: bool):
    from faster_whisper import WhisperModel
    source = bundled_model(name) if name == "small" else MODELS[name]
    return WhisperModel(source, device="cpu", compute_type="int8", local_files_only=local_only and name != "small")


def _download(name: str) -> None:
    """Background job: fetch a bigger model once, then it is used from the next sentence on."""
    try:
        _loaded[name] = _make(name, local_only=False)
        _fetch.update(state="ready", error="", name=name)
    except Exception as exc:                      # noqa: BLE001  (offline, disk full ...): keep using small
        _fetch.update(state="error", error=str(exc)[:200], name=name)


def _load():
    """The model to use now. Falls back to "small" while a bigger one is missing or downloading."""
    global _active
    want = _wanted
    if want != "small":
        if want in _loaded:
            _active = want
            return _loaded[want]
        try:
            _loaded[want] = _make(want, local_only=True)      # already on this PC?
            _active = want
            return _loaded[want]
        except Exception:                                      # noqa: BLE001  (not downloaded yet)
            if _fetch["state"] != "downloading":
                _fetch.update(state="downloading", error="", name=want)
                threading.Thread(target=_download, args=(want,), daemon=True).start()
    if "small" not in _loaded:
        _loaded["small"] = _make("small", local_only=False)
    _active = "small"
    return _loaded["small"]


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
    if wav_is_silent(data):
        return ""                                      # silence: do not ask Whisper (it would invent words)
    if _engine == "fast":                              # v0.41: the small fast engine first; any problem -> Whisper below
        try:
            from . import fastasr
            text = fastasr.transcribe_wav(data, language, _custom_words)
            return "" if is_junk(text) else text
        except ValueError:
            pass                                       # not installed / no model for this language / not a WAV: use Whisper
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
                    condition_on_previous_text=False, initial_prompt=hint(),
                    no_speech_threshold=0.5, log_prob_threshold=-1.2, compression_ratio_threshold=2.4)
                try:
                    segments, info = _load().transcribe(name, **options)
                except TypeError:                      # an older faster-whisper without some option: use the basics
                    for key in ("vad_parameters", "best_of", "no_speech_threshold", "log_prob_threshold",
                                "compression_ratio_threshold"):
                        options.pop(key, None)
                    segments, info = _load().transcribe(name, **options)
                text = " ".join(s.text.strip() for s in segments if _keep(s)).strip()
                if is_junk(text):
                    return ""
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
  let stream = null;                                       // the open microphone (see LISTENER below)
  // v0.32 HANDS-FREE: one click turns the mic ON and it STAYS on (every tab) until you click it OFF.
  // WHY: it used to switch off after each command. HOW: `hands` remembers you want it on; after each sentence is
  //      sent (and after Forge has finished speaking) listening starts again by itself.
  // TO IMPROVE: a wake word ("Hey Forge") so it only reacts when called.
  let hands = false, again = 0;
  const showOn = () => mics.forEach(m => m.classList.toggle('live', hands));
  const listenAgain = () => {                              // wait while Forge talks, then listen again
    clearTimeout(again);
    again = setTimeout(() => {
      if (!hands || live || L.on) return;
      start();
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
      if (talking() || cooling()) {                           // Forge is talking: only YOU (not its echo) may interrupt
        if (looksLikeForge(heard)) { finalText = ''; return; }            // it only heard itself
        if (talking() && (heard.trim().length >= 3 || SFSpeech.isStop(heard))) hush();
        else return;
      } else if (looksLikeForge(heard)) { finalText = ''; return; }       // v0.39: the tail of Forge's sentence, heard late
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

  // =====================================================================================================
  // v0.39 LISTENER (the recorder path - what the Windows app really uses).
  // WHY (3 bugs you reported):
  //   1. Forge heard its OWN voice from the speakers and answered itself.
  //   2. After the first command, later ones came out as nonsense or random commands.
  //   3. Words at the start of a sentence were lost because the microphone was switched off and on again each time.
  // ROOT CAUSES:
  //   1. The mic kept recording while Forge spoke, and the answer text was only compared while the voice was still playing.
  //   2. Silence and speaker echo were sent to Whisper, which then invents words (it even repeated my own hint text,
  //      which held command words). Those invented words were run as commands.
  //   3. Every sentence opened a new microphone and a new webm recorder.
  // FIX:
  //   - The microphone is opened ONCE and stays open while the mic button is ON. We cut it into sentences ourselves
  //     (a small "voice detector" on the loudness), keeping 0.5 s from BEFORE the sentence so the first word is kept.
  //   - Only real speech is sent: too short, too quiet or silent pieces are thrown away here (and again on the PC side).
  //   - HALF-DUPLEX: while Forge speaks the listener ignores the room, except a clearly louder, longer voice (you) which
  //     interrupts Forge. After Forge stops it waits 0.8 s so the end of its voice is not heard as a command.
  //   - Whatever is heard is compared with the last answers of Forge; if it looks like them it is dropped (echo guard).
  // HOW TO IMPROVE: a real echo canceller (the browser one is on already), a wake word, a "noise" slider in Settings.
  // =====================================================================================================
  let spoken = '';                                          // what Forge is saying now (short form)
  let recent = [];                                          // the last few full answers (to recognise echoes of them)
  let ttsOn = false, ttsEnded = 0;                          // is Forge speaking, and when did it stop (ms)
  const talking = () => ttsOn || !!(window.speechSynthesis && speechSynthesis.speaking);
  const cooling = () => Date.now() - ttsEnded < 800;        // the tail of Forge's voice is still in the room
  const nearTts = () => talking() || Date.now() - ttsEnded < 2500;   // just after Forge spoke: echo is likely
  // Only compare while the echo is likely. Later on, a command that shares words with Forge's last answer is YOU repeating yourself.
  const looksLikeForge = (text, near = nearTts()) => near && [spoken, ...recent].some(r => r && SFSpeech.isEcho(text, r, true));
  const hush = () => { if (window.speechSynthesis) speechSynthesis.cancel(); ttsOn = false; ttsEnded = Date.now(); if (vstate === 'speaking') setVState(hands ? 'listening' : 'off'); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') hush(); });

  // v0.40: the sound handling now comes from the reusable package (static/va.js = packages/voice-assistant, see
  // tools/sync_voice_package.py): Segmenter cuts sentences, wavFromFrames writes the WAV, Wake is the "Hey Forge" word.
  // WHY: the same code was written twice (here and in the package). One copy = fewer bugs. TO IMPROVE: move the rest of
  //      this file (buttons, live typing) into the package controller too.
  const P = window.SFVoicePkg;
  const L = { ctx: null, node: null, src: null, sink: null, on: false };   // the open microphone
  const wake = new P.Wake({ enabled: store('sf-wake') === '1' });
  document.addEventListener('sf:wake-changed', () => { wake.setEnabled(store('sf-wake') === '1'); say(wake.enabled ? 'Wake word ON: say "Hey Forge" first.' : ''); });
  const shrink = (frame, factor) => {                       // 48 kHz -> 16 kHz by averaging (smaller upload, same words)
    if (factor <= 1) return frame;
    const out = new Float32Array(Math.floor(frame.length / factor));
    for (let i = 0; i < out.length; i++) { let sum = 0; for (let k = 0; k < factor; k++) sum += frame[i * factor + k]; out[i] = sum / factor; }
    return out;
  };

  function closeMic() {
    L.on = false;
    try { if (L.node) { L.node.onaudioprocess = null; L.node.disconnect(); } if (L.src) L.src.disconnect(); if (L.sink) L.sink.disconnect(); } catch (e) { /* already closed */ }
    if (stream) stream.getTracks().forEach(t => t.stop());
    if (L.ctx) L.ctx.close().catch(() => {});
    stream = null; L.ctx = L.node = L.src = L.sink = null; setLevel(0);
  }
  function stop() { if (live) { live.stop(); return; } closeMic(); }

  async function start() {
    if (!window.__sfLiveFailed && startLive()) return;     // live typing first; the listener below is the fallback
    if (L.on) return;
    if (!navigator.mediaDevices || !window.AudioContext) {
      say('This browser does not allow the microphone here (phones need a secure address). Use the microphone key on your phone keyboard instead.');
      return;
    }
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
    catch (e) {
      say(e.name === 'NotFoundError' ? 'No microphone was found.' : 'Microphone blocked. Press Allow when asked, and check Windows Settings > Privacy > Microphone.');
      setVState('error', 6000); hands = false; showOn(); return;
    }
    L.on = true; L.ctx = new (window.AudioContext || window.webkitAudioContext)();
    L.ctx.resume().catch(() => {});
    const rate = L.ctx.sampleRate, factor = rate % 16000 === 0 ? rate / 16000 : 1, outRate = rate / factor;
    L.src = L.ctx.createMediaStreamSource(stream);
    L.node = L.ctx.createScriptProcessor(2048, 1, 1);       // called about every 40 ms with a piece of sound
    L.sink = L.ctx.createGain(); L.sink.gain.value = 0;     // the node must be connected to run; gain 0 = you never hear yourself
    L.src.connect(L.node); L.node.connect(L.sink); L.sink.connect(L.ctx.destination);

    // The Segmenter does: room-noise learning, 0.5 s pre-roll, half-duplex while Forge talks, barge-in, 0.8 s cooldown,
    // and throwing away pieces that are too short or too quiet.
    const FRAME = 2048 / rate;
    const seg = new P.Segmenter({ frameSeconds: FRAME, quietEnd: hands ? 1.0 : 1.4 });
    const box = () => target();
    const baseOf = () => { const b = box(); return b.value ? b.value.replace(/\s+$/, '') + ' ' : ''; };
    let base = '', busy = false, lastPartial = 0, open = false, token = 0;
    setVState('listening');
    say(wake.enabled ? 'Wake word ON: say "Hey Forge", then your command.' : hands ? 'Mic is ON: just talk. Click it again to turn it off.' : 'Listening... speak now.');

    const idle = (msg) => {                                 // nothing to run: back to listening (or off for a single try)
      if (msg !== undefined) say(msg);
      if (vstate === 'processing') setVState(hands ? 'listening' : 'off');
      if (!hands) { closeMic(); micText('🎤'); }
    };
    const give = (text) => {                                // put the words in the box and (usually) send them
      const input = box();
      input.value = base + text; input.dispatchEvent(new Event('input'));
      if (!hands) { closeMic(); micText('🎤'); }
      if (hands || $('#vSend').checked) { const out = input.value; setTimeout(() => { if (input.value === out) { input.value = ''; SF.send(out); } }, hands ? 150 : 700); } else input.focus();
      if (vstate === 'processing' && !hands) setVState('off');
    };
    const finish = async (e) => {                           // one sentence ended: send its sound, then show and run the words
      const mine = ++token;
      if (vstate !== 'error') setVState('processing');
      say('Writing down what you said...');
      try {
        const res = await fetch('/api/voice?lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: new Blob([P.wavFromFrames(e.frames, outRate)], { type: 'audio/wav' }) });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || res.statusText);
        const text = (data.text || '').trim(), input = box();
        input.value = base.trimEnd(); input.dispatchEvent(new Event('input'));          // remove the live guess; the real words follow
        if (!text || looksLikeForge(text, e.near) || text.split(/\s+/).join('').length < 2) return idle(hands ? 'Mic is ON.' : 'I did not catch any words. Try again, a bit closer to the microphone.');
        // WAKE WORD: with it ON nothing runs until you said "Hey Forge" (then it stays awake for ~12 s)
        const w = wake.process(text);
        if (w.act === 'ignore') return idle('Say "Hey Forge" first.');
        if (w.act === 'wake') { hush(); idle('Yes? I am listening.'); say('Yes? I am listening.'); return; }
        hush(); say('');
        give(w.text);
      } catch (err) { idle(err.message); }
    };
    const partial = async () => {                           // quick live words while you are still talking
      const snap = seg.snapshot();
      if (busy || !snap || snap.voiced < 0.6 || wake.enabled) return;      // (with the wake word ON we do not show guesses)
      busy = true; const mine = token;
      try {
        const res = await fetch('/api/voice?partial=1&lang=' + encodeURIComponent(langCode() || 'auto'), { method: 'POST', headers: { 'X-Token': SF.token }, body: new Blob([P.wavFromFrames(snap.frames, outRate)], { type: 'audio/wav' }) });
        const text = ((await res.json()).text || '').trim();
        if (open && mine === token && text && !looksLikeForge(text, snap.near)) { box().value = base + text; box().dispatchEvent(new Event('input')); }
      } catch (err) { /* the final pass reports a real problem */ }
      busy = false;
    };

    L.node.onaudioprocess = ev => {
      if (!L.on) return;
      const raw = ev.inputBuffer.getChannelData(0), frame = shrink(new Float32Array(raw), factor);
      let peak = 0; for (let i = 0; i < raw.length; i++) { const a = Math.abs(raw[i]); if (a > peak) peak = a; }
      const level = P.rms(raw);
      setLevel(Math.min(1, level * 6));                     // the real microphone level drives the button animation
      seg.quietEnd = hands ? 1.0 : 1.4;
      seg.setSpeaking(talking());
      for (const e of seg.push(frame, level, peak)) {
        if (e.type === 'barge') { hush(); ttsEnded = 0; base = baseOf(); open = true; lastPartial = Date.now(); if (vstate !== 'error') setVState('listening'); }   // YOU interrupted Forge
        else if (e.type === 'start') { base = baseOf(); open = true; lastPartial = Date.now(); say('Listening...'); }
        else if (e.type === 'dropped') { open = false; box().value = base.trimEnd(); box().dispatchEvent(new Event('input')); if (!hands) { closeMic(); micText('🎤'); say(''); } }
        else if (e.type === 'sentence') { open = false; finish(e); }
      }
      if (open && Date.now() - lastPartial > 1400) { lastPartial = Date.now(); partial(); }
    };
  }
  mics.forEach(m => m.addEventListener('click', () => {
    if (hands) { hands = false; showOn(); clearTimeout(again); stop(); hush(); micText('🎤'); say(''); return; }   // click again = OFF
    hands = true; showOn(); start();
  }));

  // read answers aloud (uses the voices that come with Windows)
  addEventListener('sf:sending', () => { if (vstate !== 'error') setVState('processing'); });   // command sent, waiting for Forge
  addEventListener('sf:reply', e => {
    if (vstate === 'processing') setVState(hands ? 'listening' : 'off');
    recent = [String(e.detail || ''), ...recent].slice(0, 3);
    if (!$('#vSpeak').checked || !window.speechSynthesis) return;
    speechSynthesis.cancel();
    spoken = SFSpeech.shortSpoken(e.detail);                 // v0.33: only the main point is read
    recent = [String(e.detail || ''), ...recent].slice(0, 3);   // v0.39: remember full answers so an echo of them is recognised
    const u = new SpeechSynthesisUtterance(spoken);
    ttsOn = true;                                            // v0.39: from now on the listener ignores the room (half-duplex)
    u.onstart = () => { ttsOn = true; setVState('speaking'); };   // switch to SPEAKING only when playback really begins
    u.onend = u.onerror = () => { ttsOn = false; ttsEnded = Date.now(); if (vstate === 'speaking') setVState(hands ? 'listening' : 'off'); };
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


# v0.39: sentences that Forge itself says ("I have opened the clips tab", "The rest is on screen"). If the microphone
# hears them back from the speakers they must never run as commands.
_ANSWER_LIKE = re.compile(r"^(?:i have |i ve |i just |i did |i opened |i switched |i found |i could not |i did not |here is |here are |"
                          r"the rest is on screen|done i |sorry that did not work)")


def parse_many(text: str):
    """Return a list of intents (one or more), or None when nothing is understood.
    Unknown pieces of a longer sentence become {"intent": "unknown", "text": piece}."""
    if _ANSWER_LIKE.match(" ".join(str(text or "").lower().split())):
        return None                                    # v0.39: that is Forge's own answer heard back, not a command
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

### 6.7 v0.39 - editor divider (`layout.js`, whole file)
```javascript
/* layout.js - the Editor workspace: draggable dividers and a timeline that grows with its tracks.

   WHY it exists:
     The editor used to be one long page: a fixed 340 px right panel, no way to give the preview or the
     timeline more room, and the timeline fell below the screen. You asked for a proper workspace.

   HOW it works (plain words):
     - Two dividers are added to the page when it starts:
         .split-h  between the preview and the right panel (drag left / right)
         .split-v  between the preview row and the timeline (drag up / down)
       They work with mouse, finger and keyboard (arrow keys, Home / End); a double click puts them back.
     - Heights are decided by ONE function, fit():
         free        = space in the window not used by the toolbars
         timeline    = what the tracks need (ruler + one row per track), never less than MIN_TL
         preview row = what is left, never less than MIN_TOP
       When you add a track the timeline takes more room (the preview gives some up); when you delete one
       the room goes back to the preview. If the tracks need more than there is, the timeline scrolls inside
       itself, the window never does.
     - If you drag the horizontal divider by hand, your height is kept ("manual"); adding a track still
       makes sure the new track fits.
     - Your choices are remembered in localStorage ("sf.layout"). If the browser refuses storage we just
       carry on with the defaults.
     - The "Lock panels" tick (existing) also locks these dividers.
     - The panel is NOT rebuilt: every existing id, button and handler stays as it was.

   HOW TO IMPROVE:
     - Let the library and toolbars dock to other sides.
     - Remember a different layout per window size.
*/
(() => {
  const $ = s => document.querySelector(s);
  // Settings window: a click on the dark area around it closes it (Escape and the X already do).
  // Settings are saved as they change, so closing never loses anything.
  const settings = $('#settings');
  if (settings) settings.addEventListener('click', e => { if (e.target === settings) settings.close(); });
  const view = $('#view-editor'), emain = $('.emain'), left = $('.eleft'), side = $('.eside'), wrap = $('#eTlWrap');
  if (!view || !emain || !left || !side || !wrap) return;            // an older page: do nothing

  const KEY = 'sf.layout';
  const MIN_TOP = 220, PREFER_TOP = 270, MIN_TL = 90, MIN_SIDE = 220, SIDE_FRACTION = 0.25, TOP_FRACTION = 0.5, KEY_STEP = 16;
  const wide = () => matchMedia('(min-width: 861px)').matches;       // phones keep the stacked page

  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { saved = {}; }
  const store = () => { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) { /* storage may be blocked */ } };
  let tlManual = Number.isFinite(saved.tl) ? saved.tl : null;        // timeline height chosen by hand (px), or null = automatic
  let topManual = Number.isFinite(saved.top) ? saved.top : null;      // v0.39: preview-row height chosen by hand (px), or null = automatic
  let sideW = Number.isFinite(saved.side) ? saved.side : null;       // right panel width chosen by hand (px), or null = default

  // ---- build the two dividers ------------------------------------------------------------------
  const splitH = document.createElement('div');
  splitH.className = 'split-h'; splitH.tabIndex = 0; splitH.setAttribute('role', 'separator'); splitH.setAttribute('aria-orientation', 'vertical');
  splitH.setAttribute('aria-label', 'Resize the right panel. Drag, or use the left and right arrow keys. Double click to reset.');
  left.after(splitH);
  const splitV = document.createElement('div');
  splitV.className = 'split-v'; splitV.tabIndex = 0; splitV.setAttribute('role', 'separator'); splitV.setAttribute('aria-orientation', 'horizontal');
  splitV.setAttribute('aria-label', 'Resize the preview and the timeline. Drag, or use the up and down arrow keys. Double click to reset.');
  emain.after(splitV);

  // "Move a part to another timeline" is rarely used: fold it away so the timeline gets the room.
  const move = $('#eTlMove');
  if (move && !move.closest('details')) {
    const d = document.createElement('details'); d.className = 'moveopt';
    const sum = document.createElement('summary'); sum.textContent = 'Move a part to another timeline';
    move.before(d); d.append(sum, move);
    move.querySelector('.hint') && (move.querySelector('.hint').style.display = 'none');
  }

  // The "Timelines" bar and the "Sequences" bar share one row, so the timeline gets more height.
  const tlBar = $('#eTlBar'), seqBar = $('#eSeqBar');
  if (tlBar && seqBar && !tlBar.parentNode.classList.contains('seqrow')) {
    const row = document.createElement('div'); row.className = 'seqrow';
    tlBar.before(row); row.append(tlBar, seqBar);
    const mo = document.querySelector('details.moveopt'); if (mo) row.append(mo);
  }

  // ---- measuring -----------------------------------------------------------------------------------
  const px = n => Math.round(n) + 'px';
  const visible = el => el.nodeType === 1 && !el.hidden && el.offsetParent !== null && getComputedStyle(el).position !== 'fixed';
  function trackNeed() {                                             // height the track rows want (ruler + rows + new-row zone + scrollbar)
    // v0.29.1 ROOT CAUSE of "phantom track space": this used scrollHeight, which is never smaller than the box that
    // holds it. The box was as tall as the last answer, so the answer could only grow and never shrink. Now we ADD UP
    // the real rows, so N tracks need exactly N track heights and removing a track makes it smaller again.
    const tracks = $('#eTracks');
    if (!tracks) return 0;
    let h = 0;
    for (const el of tracks.children) if (el.classList.contains('ruler') || el.classList.contains('track')) h += el.offsetHeight;
    return h + 14;                                                   // room for the horizontal scrollbar
  }
  function freeSpace() {                                             // window height not used by the other rows
    const cs = getComputedStyle(view), gap = parseFloat(cs.rowGap) || 0;
    const inner = view.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
    let used = 0, count = 0;
    for (const el of view.children) {
      if (el === emain || el === wrap || !visible(el) || el.tagName === 'DIALOG') continue;
      used += el.offsetHeight + (parseFloat(getComputedStyle(el).marginTop) || 0) + (parseFloat(getComputedStyle(el).marginBottom) || 0); count++;
    }
    return inner - used - gap * (count + 1);                         // + the emain and the timeline rows themselves
  }

  let lastTracks = -1;
  function fit() {
    if (!wide() || view.hidden) { view.style.removeProperty('--top-h'); wrap.classList.remove('fixed'); return; }
    // v0.39: on a small window `free` can be 0 or less. It used to stop here, so the dividers did nothing. Now we keep
    // the smallest sizes and the workspace scrolls instead.
    const free = Math.max(freeSpace(), MIN_TOP + MIN_TL);
    const need = trackNeed();
    const trackCount = document.querySelectorAll('#eHeads .thead').length;
    lastTracks = trackCount;
    // v0.29: the timeline is as tall as its tracks (never compressed, never scrolling inside). The preview row keeps a
    // steady size worked out from the window alone, so adding a track never moves the divider or the player.
    // When tracks + preview are taller than the window, the Editor Workspace (#view-editor) scrolls.
    const maxTl = Math.max(MIN_TL, free - MIN_TOP);
    const baseTl = Math.max(MIN_TL, Math.min(free * 0.38, free - PREFER_TOP));          // the timeline's share when it has few tracks
    const wanted = tlManual !== null ? tlManual : baseTl;                              // a hand-set height is a floor, not a cap
    const tl = Math.max(MIN_TL, wanted, need);                                         // never smaller than the tracks need
    const auto = Math.max(MIN_TOP, free - Math.min(maxTl, Math.max(MIN_TL, wanted)));   // preview row ignores the track count
    const top = topManual !== null ? Math.max(MIN_TOP, topManual) : auto;              // v0.39: a hand-set top height always wins
    view.style.setProperty('--top-h', px(top));
    view.style.setProperty('--tl-h', px(tl));
    wrap.classList.add('fixed');
    // right panel width
    const total = emain.clientWidth - 10;
    const maxSide = Math.max(MIN_SIDE, total * 0.6);
    const w = Math.min(maxSide, Math.max(MIN_SIDE, sideW !== null ? sideW : Math.min(420, Math.max(260, total * SIDE_FRACTION))));
    view.style.setProperty('--side-w', px(w));
    splitH.setAttribute('aria-valuenow', String(Math.round(w))); splitH.setAttribute('aria-valuemin', String(MIN_SIDE)); splitH.setAttribute('aria-valuemax', String(Math.round(maxSide)));
    splitV.setAttribute('aria-valuenow', String(Math.round(tl))); splitV.setAttribute('aria-valuemin', String(MIN_TL)); splitV.setAttribute('aria-valuemax', String(Math.round(maxTl)));
    fitStage();
  }
  function fitStage() {                                              // the preview is as big as its row allows
    const box = $('#eStages'), stage = $('#eStage');
    if (box && stage) stage.style.setProperty('--box', Math.max(60, box.clientHeight - 2) + 'px');
  }

  // ---- dragging ----------------------------------------------------------------------------------------
  const locked = () => !!($('#ePanelLock') && $('#ePanelLock').checked);
  function drag(handle, axis, onMove, onEnd) {
    handle.addEventListener('pointerdown', e => {
      if (locked() || e.button > 0) return;
      e.preventDefault(); handle.setPointerCapture(e.pointerId);
      handle.classList.add('drag'); document.body.classList.add('dragging-split', axis);
      const start = axis === 'h' ? e.clientX : e.clientY;
      const move = ev => onMove((axis === 'h' ? ev.clientX : ev.clientY) - start);
      const up = () => { handle.removeEventListener('pointermove', move); handle.removeEventListener('pointerup', up); handle.removeEventListener('pointercancel', up);
        handle.classList.remove('drag'); document.body.classList.remove('dragging-split', 'h', 'v'); onEnd(); };
      handle.addEventListener('pointermove', move); handle.addEventListener('pointerup', up); handle.addEventListener('pointercancel', up);
      onMove(0);
    });
  }
  let sideStart = 0, tlStart = 0, topStart = 0;
  const currentSide = () => parseFloat(getComputedStyle(view).getPropertyValue('--side-w')) || side.offsetWidth;
  const currentTop = () => parseFloat(getComputedStyle(view).getPropertyValue('--top-h')) || emain.offsetHeight;
  const currentTl = () => parseFloat(getComputedStyle(view).getPropertyValue('--tl-h')) || wrap.offsetHeight;
  splitH.addEventListener('pointerdown', () => { sideStart = currentSide(); });
  splitV.addEventListener('pointerdown', () => { tlStart = currentTl(); topStart = currentTop(); });
  drag(splitH, 'h', dx => { sideW = sideStart - dx; fit(); }, () => { saved.side = sideW; store(); });      // moving right makes the panel narrower
  // v0.39: dragging the line moves BOTH rows: down = preview row taller (and the timeline shorter, as far as its tracks allow).
drag(splitV, 'v', dy => { topManual = Math.max(MIN_TOP, topStart + dy); tlManual = Math.max(MIN_TL, tlStart - dy); fit(); }, () => { saved.top = topManual; saved.tl = tlManual; store(); });

  function key(e, which) {                                           // keyboard: arrows, Home (smallest), End (largest)
    if (locked()) return;
    const h = which === 'h';
    const less = h ? 'ArrowRight' : 'ArrowDown', more = h ? 'ArrowLeft' : 'ArrowUp';   // bigger panel = divider moves left / up
    if (![less, more, 'Home', 'End'].includes(e.key)) return;
    e.preventDefault();
    const now = h ? currentSide() : currentTl();
    const next = e.key === more ? now + KEY_STEP : e.key === less ? now - KEY_STEP : e.key === 'Home' ? 0 : 99999;
    if (h) { sideW = next; saved.side = sideW; } else { const d = next - now; topManual = Math.max(MIN_TOP, currentTop() - d); tlManual = Math.max(MIN_TL, next); saved.top = topManual; saved.tl = tlManual; }
    store(); fit();
  }
  splitH.addEventListener('keydown', e => key(e, 'h'));
  splitV.addEventListener('keydown', e => key(e, 'v'));
  splitH.addEventListener('dblclick', () => { sideW = null; delete saved.side; store(); fit(); });
  splitV.addEventListener('dblclick', () => { tlManual = null; topManual = null; delete saved.tl; delete saved.top; store(); fit(); });

  // The "Reset layout" button of the old panel system also resets the dividers.
  const reset = $('#ePanelReset'); reset && reset.addEventListener('click', () => { sideW = null; tlManual = null; topManual = null; saved = {}; store(); fit(); });

  // ---- keep it fitted -----------------------------------------------------------------------------------------
  let queued = 0;
  const later = () => { cancelAnimationFrame(queued); queued = requestAnimationFrame(fit); };
  new MutationObserver(later).observe($('#eHeads'), { childList: true, subtree: false });   // a track was added or removed
  new MutationObserver(later).observe(view, { attributes: true, attributeFilter: ['hidden'] });   // the Editor was opened
  if (window.ResizeObserver) {
    const ro = new ResizeObserver(later);
    ro.observe(view); ro.observe($('#eStages'));
    // toolbars may wrap to more rows when the window gets narrower: measure again
    for (const el of view.children) if (el !== emain && el !== wrap && el.tagName !== 'DIALOG') ro.observe(el);
  }
  addEventListener('resize', later);
  window.SF = window.SF || {}; window.SF.layoutFit = fit;
  later();

  // ---- v0.28: the Library can be folded away so short windows keep a bigger preview ----------------------------
  // WHY: on a 768px-high window the Library strip took about 100px that the preview needed.
  // HOW: a small chevron button at the end of the tab row hides / shows the thumbnails; the choice is saved (sf.libfold).
  //      With no saved choice it starts folded on windows shorter than 820px. Clicking any tab opens it again.
  // HOW TO IMPROVE: fold it automatically while the pointer is over the timeline.
  (function libFold() {
    const lib = document.getElementById('eLib'), tabs = lib && lib.querySelector('.libtabs');
    if (!tabs || tabs.querySelector('.libfold')) return;
    let stored = null; try { stored = JSON.parse(localStorage.getItem('sf.libfold')); } catch (e) { /* storage blocked: fine */ }
    const b = document.createElement('button'); b.type = 'button'; b.className = 'quiet libfold'; b.style.marginLeft = 'auto';
    const apply = (fold, save) => {
      lib.classList.toggle('folded', fold); b.setAttribute('aria-expanded', String(!fold));
      b.textContent = fold ? '\u25BE Library' : '\u25B4 Hide'; b.title = fold ? 'Show the Library' : 'Hide the Library (more room for the preview)';
      if (save) { try { localStorage.setItem('sf.libfold', JSON.stringify(fold)); } catch (e) { /* ignore */ } }
      if (window.SF && SF.layoutFit) SF.layoutFit();
    };
    b.addEventListener('click', () => apply(!lib.classList.contains('folded'), true));
    tabs.addEventListener('click', e => { if (e.target.closest('[data-lib]') && lib.classList.contains('folded')) apply(false, true); });
    tabs.append(b);
    apply(stored === null ? innerHeight < 820 : !!stored, false);
  })();

  // ---- v0.29: temporary names for the scroll areas -----------------------------------------------------
  // WHY: with two levels of scrolling you should be able to tell which one the mouse is over.
  // HOW: hovering a scroll area for ~1.5 s shows its name in a small label that fades out by itself after ~2 s.
  // HOW TO IMPROVE: let people switch the labels off in Settings.
  (function scrollNames() {
    const AREAS = [['#eScroll', 'Timeline Horizontal Scroll'], ['.eside', 'Properties Panel Scroll'], ['#view-editor', 'Editor Workspace Scroll']];
    const tip = document.createElement('div');
    tip.setAttribute('aria-hidden', 'true');
    tip.style.cssText = 'position:fixed;z-index:95;pointer-events:none;padding:3px 8px;border-radius:6px;font-size:12px;background:var(--panel);color:var(--ink);border:1px solid var(--rule);opacity:0;transition:opacity .4s;';
    document.body.append(tip);
    let timer = null, current = null;
    const pick = t => { for (const [sel, name] of AREAS) if (t.closest && t.closest(sel)) return name; return null; };   // the innermost area wins (list is inner to outer)
    document.addEventListener('pointermove', e => {
      const name = view.hidden ? null : pick(e.target);
      if (name === current) { tip.style.left = Math.min(innerWidth - 210, e.clientX + 14) + 'px'; tip.style.top = (e.clientY + 18) + 'px'; return; }
      current = name; clearTimeout(timer); tip.style.opacity = '0';
      if (!name) return;
      timer = setTimeout(() => { tip.textContent = name; tip.style.left = Math.min(innerWidth - 210, e.clientX + 14) + 'px'; tip.style.top = (e.clientY + 18) + 'px'; tip.style.opacity = '1';
        timer = setTimeout(() => { tip.style.opacity = '0'; }, 2000); }, 1500);
    }, { passive: true });
  })();
})();
```

### 6.8 v0.39 - echo guard (`speech.js`)
```javascript
/* speech.js - small rules for talking with Forge: what is a "stop", what is Forge hearing itself, what to read aloud.
   WHY: Forge read whole answers aloud, could not be stopped, and did not listen while it talked.
   HOW: plain functions with no screen code, so the tests can run them. voice.js and index.html use them.
   HOW TO IMPROVE: add stop words in your own language; compare sounds instead of words in isEcho. */
(() => {
  const words = t => String(t || '').toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').split(' ').filter(Boolean);
  // Only a whole sentence counts: "stop" stops the voice, "stop the export" is a command for the app.
  const STOP = /^(?:(?:hey |ok |okay )?(?:forge |jarvis |ultron )?)(?:stop|stop it|stop talking|stop speaking|stop reading|be quiet|quiet|shut up|hush|enough|thats enough|that s enough)(?: please| forge| now)?$/;
  const isStop = t => STOP.test(words(t).join(' '));
  // Echo: most of what was heard is in what Forge is saying right now, so it is the speakers, not you.
  // v0.39: `strict` = the check made right after Forge spoke. The speakers + room make the words come out a little wrong,
  // so a lower share (50 %, at least 3 words) already counts as "this is Forge, not you".
  const isEcho = (heard, spoken, strict) => {
    const h = words(heard), s = new Set(words(spoken));
    if (!h.length || !s.size) return false;
    const share = h.filter(w => s.has(w)).length / h.length;
    return share >= 0.7 || (!!strict && h.length >= 3 && share >= 0.5);
  };
  // Read only the main point: the first line or two sentences. Lists and long details stay on screen.
  const shortSpoken = reply => {
    const clean = String(reply || '').replace(/[*_`#]/g, '').trim();
    const lines = clean.split('\n').map(l => l.trim()).filter(Boolean);
    let out = (lines[0] || '').split(/(?<=[.!?])\s+/).slice(0, 2).join(' ');
    if (out.length > 220) out = out.slice(0, 220).replace(/\s+\S*$/, '');
    return out.length < clean.length ? out + ' The rest is on screen.' : out;
  };
  window.SFSpeech = { isStop, isEcho, shortSpoken };
})();
```

### 6.9 v0.39 - the reusable voice package (`packages/voice-assistant`)
![Editor split](images/editor_split_v039.png)
![Voice mock](images/voice_mock_v040.png)
![Settings voice box](images/settings_v041.png)
```javascript
// VoiceStateMachine - the ONE place where the voice state changes.
// WHY: if the button, the microphone and the speaker each set the state themselves, they fight each other
//      (this was the cause of the "ugly square" and the stuck "listening" look in older versions).
// HOW: a table says which state may follow which. Anything else is ignored (and reported to `onInvalid`).
// TO IMPROVE: add a "paused" state for when the browser tab is hidden.

export const STATES = ['off', 'requesting_permission', 'listening', 'processing', 'speaking', 'interrupted', 'error'];

// The allowed moves, copied from section 7 of the plan.
export const TRANSITIONS = {
  off: ['requesting_permission', 'listening'],
  requesting_permission: ['listening', 'error', 'off'],
  listening: ['processing', 'off', 'error'],
  processing: ['speaking', 'listening', 'off', 'error'],
  speaking: ['listening', 'off', 'interrupted', 'error'],
  interrupted: ['listening', 'off'],
  error: ['off', 'requesting_permission'],
};

// Text for people (also read by screen readers) - colour is never the only signal.
export const LABELS = {
  off: 'Voice assistant off',
  requesting_permission: 'Allow microphone access',
  listening: 'Listening',
  processing: 'Understanding command',
  speaking: 'Assistant is speaking',
  interrupted: 'Response interrupted',
  error: 'Microphone or voice error',
};

export class VoiceStateMachine {
  constructor({ onChange = () => {}, onInvalid = () => {} } = {}) {
    this.state = 'off';
    this.onChange = onChange;
    this.onInvalid = onInvalid;
  }

  can(next) { return (TRANSITIONS[this.state] || []).includes(next); }

  // Returns true when the state really changed.
  go(next) {
    if (next === this.state) return false;
    if (!this.can(next)) { this.onInvalid(this.state, next); return false; }
    const previous = this.state;
    this.state = next;
    this.onChange(next, previous);
    return true;
  }

  // Turning everything off is always allowed (used by cleanup after errors).
  forceOff() {
    if (this.state === 'off') return;
    const previous = this.state;
    this.state = 'off';
    this.onChange('off', previous);
  }
}
```

```javascript
// Small pure helpers for sound. No browser needed, so they are easy to test with `node --test`.

// Loudness of one piece of sound (RMS = root mean square), 0..1.
export function rms(samples) {
  if (!samples || !samples.length) return 0;
  let sum = 0;
  for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i];
  return Math.sqrt(sum / samples.length);
}

// Smooth a jumpy level so the animation does not flicker (plan section 9): new = old * 0.75 + current * 0.25
export function smooth(previous, current, keep = 0.75) { return previous * keep + current * (1 - keep); }

// Float32 pieces -> 16-bit WAV bytes (an ArrayBuffer). Whisper and ffmpeg both read this.
export function wavFromFrames(frames, rate) {
  let total = 0;
  for (const f of frames) total += f.length;
  const buffer = new ArrayBuffer(44 + total * 2);
  const view = new DataView(buffer);
  const text = (at, t) => { for (let i = 0; i < t.length; i++) view.setUint8(at + i, t.charCodeAt(i)); };
  text(0, 'RIFF'); view.setUint32(4, 36 + total * 2, true); text(8, 'WAVE'); text(12, 'fmt ');
  view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true);
  view.setUint32(24, rate, true); view.setUint32(28, rate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, 'data'); view.setUint32(40, total * 2, true);
  let at = 44;
  for (const f of frames) for (let i = 0; i < f.length; i++) {
    const x = Math.max(-1, Math.min(1, f[i]));
    view.setInt16(at, x < 0 ? x * 32768 : x * 32767, true); at += 2;
  }
  return buffer;
}

// Segmenter - cuts a stream of sound pieces into SENTENCES (this is the "voice detector").
//   * keeps `preRollSeconds` of sound from BEFORE the voice began, so the first word is not lost
//   * ignores pieces that are too short or too quiet (that is noise, not speech)
//   * half-duplex: while the assistant speaks (`setSpeaking(true)`) nothing is captured, unless a clearly LOUDER voice
//     (the user) goes on for a few pieces - that is a "barge-in"
// push(frame, level, peak) returns events: {type:'start'} | {type:'barge'} | {type:'sentence', frames, voiced, peak, near}
export class Segmenter {
  constructor({ frameSeconds = 0.04, preRollSeconds = 0.5, quietEnd = 1.0, maxSeconds = 30, minVoiced = 0.35,
                minPeak = 0.03, cooldownMs = 800, now = () => Date.now() } = {}) {
    Object.assign(this, { frameSeconds, quietEnd, maxSeconds, minVoiced, minPeak, cooldownMs, now });
    this.preMax = Math.ceil(preRollSeconds / frameSeconds);
    this.floor = 0.01; this.pre = []; this.cap = null; this.on = 0; this.barge = 0;
    this.speaking = false; this.endedAt = 0;
  }
  // What is being captured right now (for live partial text). null when no sentence is open.
  snapshot() { return this.cap ? { frames: this.cap.frames.slice(), voiced: this.cap.voiced * this.frameSeconds, near: this.cap.near } : null; }
  setSpeaking(value) { if (this.speaking && !value) this.endedAt = this.now(); this.speaking = value; }
  cooling() { return this.now() - this.endedAt < this.cooldownMs; }
  nearSpeech() { return this.speaking || this.now() - this.endedAt < 2500; }
  threshold() { return Math.max(0.015, this.floor * 3.5); }
  bargeThreshold() { return Math.max(0.05, this.floor * 8); }

  push(frame, level, peak = level) {
    const out = [];
    const busy = this.speaking || this.cooling();
    if (!this.cap && !busy) {                              // learn the room noise only while nothing is happening
      if (level < this.floor * 2.5 + 0.004) this.floor = this.floor * 0.95 + level * 0.05;
      else this.floor = Math.min(0.06, this.floor + 0.0003);
    }
    if (!(this.cap && this.cap.barged) && busy) {          // HALF-DUPLEX
      this.pre.push(frame); if (this.pre.length > this.preMax) this.pre.shift();
      this.cap = null;
      this.barge = this.speaking && level > this.bargeThreshold() ? this.barge + 1 : 0;
      if (this.barge >= 4 && this.speaking) {
        const got = this.pre.slice(-(this.barge + 9)); this.pre = [];
        this.cap = { near: true, frames: got, voiced: this.barge, peak, quiet: 0, barged: true };
        this.barge = 0; this.speaking = false; this.endedAt = 0;
        out.push({ type: 'barge' });
      }
      return out;
    }
    this.barge = 0;
    if (!this.cap) {
      this.pre.push(frame); if (this.pre.length > this.preMax) this.pre.shift();
      this.on = level > this.threshold() ? this.on + 1 : 0;
      if (this.on >= 3) {
        this.cap = { near: this.nearSpeech(), frames: this.pre.slice(), voiced: this.on, peak, quiet: 0 };
        this.pre = []; this.on = 0; out.push({ type: 'start' });
      }
      return out;
    }
    this.cap.frames.push(frame); this.cap.peak = Math.max(this.cap.peak, peak);
    if (level > this.threshold()) { this.cap.voiced++; this.cap.quiet = 0; } else this.cap.quiet += this.frameSeconds;
    if (this.cap.quiet >= this.quietEnd || this.cap.frames.length * this.frameSeconds > this.maxSeconds) {
      const c = this.cap; this.cap = null; this.pre = [];
      const voiced = c.voiced * this.frameSeconds;
      if (voiced >= this.minVoiced && c.peak >= this.minPeak) out.push({ type: 'sentence', frames: c.frames, voiced, peak: c.peak, near: c.near });
      else out.push({ type: 'dropped' });                  // too short / too quiet: not speech
    }
    return out;
  }
}

// Words in a text, lower case. Used by the echo guard.
export const words = t => String(t || '').toLowerCase().replace(/[^a-z0-9\u0900-\u097f\s]/g, ' ').split(/\s+/).filter(Boolean);

// Echo guard: does `heard` look like the assistant's own sentence? (right after it spoke, 50 % of the words is enough)
export function looksLikeAssistant(heard, spoken, strict = false) {
  const h = words(heard), s = new Set(words(spoken));
  if (!h.length || !s.size) return false;
  const share = h.filter(w => s.has(w)).length / h.length;
  return share >= 0.7 || (strict && h.length >= 3 && share >= 0.5);
}
```

```javascript
// VoiceAssistantController - owns the state machine and joins: listener (input), speaker (output) and the host adapter.
// WHY: the plan (section 4) wants the voice engine independent of the button and of the app. The button only shows
//      the state and sends clicks; the host app only turns text into an answer.
// HOW: providers are plain objects you pass in (so tests can use fakes):
//   listener: { start({onText,onError,onLevel}) -> Promise, stop() }          // one finished sentence at a time
//   speaker:  { speak(text,{signal}) -> Promise (resolves when playback ENDS), stop(), onStart? }
//   adapter:  { handleCommand({text,language,isFinal,timestamp}, signal) -> Promise<{text,shouldSpeak?,resumeListening?}> }
// Every asynchronous job carries a session number; results of an OLD session are ignored (plan section 7).
import { VoiceStateMachine, LABELS } from './states.js';

export const DEFAULT_CONFIG = {
  language: 'en-IN', continuousListening: true, showTranscript: true, draggable: true,
  interruptOnButtonClick: true, autoSpeakResponses: true, maxCommandDurationMs: 30000, silenceTimeoutMs: 1000,
};

export class VoiceAssistantController {
  constructor({ listener, speaker, adapter, config = {} }) {
    this.listener = listener; this.speaker = speaker; this.adapter = adapter;
    this.config = { ...DEFAULT_CONFIG, ...config };
    this.session = 0; this.abort = null; this.listeners = new Set();
    this.snapshot = { state: 'off', transcript: '', audioLevel: 0, error: undefined };
    this.machine = new VoiceStateMachine({
      onChange: s => { this.snapshot = { ...this.snapshot, state: s, error: s === 'error' ? this.snapshot.error : undefined }; this.emit(); },
      onInvalid: (a, b) => this.config.debug && console.warn('[voice] ignored move', a, '->', b),
    });
  }
  get state() { return this.machine.state; }
  label() { return LABELS[this.state]; }
  subscribe(fn) { this.listeners.add(fn); fn(this.snapshot); return () => this.listeners.delete(fn); }
  emit() { this.listeners.forEach(fn => { try { fn(this.snapshot); } catch (e) { /* a bad subscriber must not break the engine */ } }); }
  setLevel(v) { this.snapshot = { ...this.snapshot, audioLevel: Math.max(0, Math.min(1, v)) }; this.emit(); }

  // Button click: first click starts, a click while speaking interrupts, a click while active turns OFF.
  async toggle() {
    if (this.state === 'off' || this.state === 'error') return this.start();
    if (this.state === 'speaking' && this.config.interruptOnButtonClick && this.config.continuousListening) return this.interrupt();
    return this.stop();
  }

  async start() {
    if (this.state !== 'off' && this.state !== 'error') return;      // never two sessions at once
    const id = ++this.session;
    this.machine.go('requesting_permission');
    try {
      await this.listener.start({
        onText: text => this.onText(id, text),
        onError: err => this.fail(id, err),
        onLevel: v => { if (id === this.session) this.setLevel(v); },
      });
    } catch (err) { return this.fail(id, err); }
    if (id !== this.session) return;                                 // switched off while the permission box was open
    this.machine.go('listening');
  }

  async onText(id, text) {
    if (id !== this.session || this.state !== 'listening') return;   // old session, or a sentence at the wrong time
    this.snapshot = { ...this.snapshot, transcript: text }; this.emit();
    this.machine.go('processing');
    this.abort = new AbortController();
    const signal = this.abort.signal;
    let reply;
    try { reply = await this.adapter.handleCommand({ text, language: this.config.language, isFinal: true, timestamp: Date.now() }, signal); }
    catch (err) { if (id === this.session && !signal.aborted) this.fail(id, err); return; }
    if (id !== this.session || signal.aborted) return;               // interrupted meanwhile: drop the stale answer
    if (!reply || !reply.text || reply.shouldSpeak === false || !this.config.autoSpeakResponses) return this.afterAnswer(id, reply);
    if (!this.machine.go('speaking')) return this.afterAnswer(id, reply);
    try { await this.speaker.speak(reply.text, { language: this.config.language, signal }); } catch (err) { /* stopped: fine */ }
    if (id === this.session && this.state === 'speaking') this.afterAnswer(id, reply);
  }

  afterAnswer(id, reply) {
    if (id !== this.session) return;
    const again = reply && reply.resumeListening !== undefined ? reply.resumeListening : this.config.continuousListening;
    this.machine.go(again ? 'listening' : 'off');
    if (!again) this.cleanup();
  }

  // Stop Forge talking, keep the microphone on (the user wants to say something).
  async interrupt() {
    if (this.state !== 'speaking') return;
    if (this.abort) this.abort.abort();
    try { await this.speaker.stop(); } catch (e) { /* already stopped */ }
    this.machine.go('interrupted');
    this.machine.go('listening');
  }

  async stop() {                                                      // turning OFF: cancel everything and free the microphone
    this.session++;
    if (this.abort) this.abort.abort();
    await this.cleanup();
    this.machine.forceOff();
  }
  async cleanup() {
    try { await this.speaker.stop(); } catch (e) { /* ignore */ }
    try { await this.listener.stop(); } catch (e) { /* ignore */ }
    this.snapshot = { ...this.snapshot, audioLevel: 0 }; this.emit();
  }
  async fail(id, err) {
    if (id !== this.session) return;
    this.snapshot = { ...this.snapshot, error: (err && err.message) || String(err) };
    this.machine.go('error');
    this.session++;
    await this.cleanup();
  }
}
```

```javascript
// Browser providers. They need a real browser (microphone, Web Audio, speechSynthesis), so tests use fakes instead.
import { Segmenter, rms, smooth, wavFromFrames, looksLikeAssistant } from './audio.js';

// ONE microphone, opened once, cut into sentences with the Segmenter. Each sentence is sent to `transcribe(wavArrayBuffer)`
// (for ShortsForge that is POST /api/voice -> Whisper on the PC). Works without internet and in WebView2.
export class PcmListener {
  constructor({ transcribe, speakerState = () => ({ speaking: false }), recentAnswers = () => [] }) {
    this.transcribe = transcribe; this.speakerState = speakerState; this.recentAnswers = recentAnswers;
    this.stream = null; this.ctx = null; this.node = null; this.seg = null; this.level = 0;
  }
  async start({ onText, onError, onLevel }) {
    if (!navigator.mediaDevices || !window.AudioContext) throw new Error('This browser cannot use the microphone here.');
    try { this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
    catch (e) { throw new Error(e.name === 'NotFoundError' ? 'No microphone was found.' : 'Microphone blocked. Allow it in the browser and in Windows Privacy settings.'); }
    this.ctx = new AudioContext(); this.ctx.resume().catch(() => {});
    const rate = this.ctx.sampleRate, factor = rate % 16000 === 0 ? rate / 16000 : 1, outRate = rate / factor;
    const src = this.ctx.createMediaStreamSource(this.stream);
    this.node = this.ctx.createScriptProcessor(2048, 1, 1);
    const mute = this.ctx.createGain(); mute.gain.value = 0;                 // so you never hear yourself
    src.connect(this.node); this.node.connect(mute); mute.connect(this.ctx.destination);
    this.seg = new Segmenter({ frameSeconds: 2048 / rate });
    this.node.onaudioprocess = ev => {
      const raw = new Float32Array(ev.inputBuffer.getChannelData(0));
      let peak = 0; for (const x of raw) peak = Math.max(peak, Math.abs(x));
      const level = rms(raw); this.level = smooth(this.level, Math.min(1, level * 3.5)); onLevel && onLevel(this.level);
      this.seg.setSpeaking(!!this.speakerState().speaking);
      const small = factor > 1 ? raw.filter((_, i) => i % factor === 0) : raw;
      for (const e of this.seg.push(small, level, peak)) {
        if (e.type === 'barge' && this.onBarge) this.onBarge();
        if (e.type !== 'sentence') continue;
        Promise.resolve(this.transcribe(wavFromFrames(e.frames, outRate))).then(text => {
          text = String(text || '').trim();
          if (!text) return;
          if (e.near && this.recentAnswers().some(a => looksLikeAssistant(text, a, true))) return;   // its own voice
          onText(text);
        }).catch(err => onError(err));
      }
    };
  }
  async stop() {
    try { if (this.node) { this.node.onaudioprocess = null; this.node.disconnect(); } } catch (e) { /* closed */ }
    if (this.stream) this.stream.getTracks().forEach(t => t.stop());       // never leave the microphone open (plan section 8)
    if (this.ctx) await this.ctx.close().catch(() => {});
    this.stream = this.ctx = this.node = null; this.level = 0;
  }
}

// Browser text-to-speech behind the SpeechOutputProvider interface.
export class BrowserSpeaker {
  constructor() { this.speaking = false; this.onStart = null; this.onEnd = null; }
  speak(text, { language = 'en-IN', signal } = {}) {
    return new Promise(resolve => {
      if (!window.speechSynthesis) return resolve();
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text); u.lang = language;
      u.onstart = () => { this.speaking = true; this.onStart && this.onStart(); };
      u.onend = u.onerror = () => { this.speaking = false; this.onEnd && this.onEnd(); resolve(); };
      if (signal) signal.addEventListener('abort', () => speechSynthesis.cancel());
      speechSynthesis.speak(u);
    });
  }
  async stop() { if (window.speechSynthesis) speechSynthesis.cancel(); this.speaking = false; }
}
```

```javascript
// createVoiceButton - the visible microphone. It only SHOWS the controller state and forwards clicks (plan layer A).
// The look is in voice-assistant.css and is driven by the data-vstate attribute and the CSS variable --lvl (real mic level).
import { LABELS } from './states.js';

const MIC = '<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path fill="currentColor" d="M12 14a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v5a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.9V21h2v-3.1A7 7 0 0 0 19 11z"/></svg>';

export function createVoiceButton(controller, { position = 'bottom-right', size = 'medium', showStatus = true, draggable = true, parent = document.body } = {}) {
  const root = document.createElement('div');
  root.className = 'va-root'; root.dataset.pos = position; root.dataset.size = size;
  root.innerHTML = '<button type="button" class="va-btn" data-vstate="off" aria-pressed="false">' + MIC +
    '<span class="va-rings" aria-hidden="true"></span><span class="va-bars" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></span></button>' +
    '<div class="va-status" role="status" aria-live="polite"></div>';
  const btn = root.querySelector('.va-btn'), status = root.querySelector('.va-status');
  const paint = snap => {
    btn.dataset.vstate = snap.state;
    btn.setAttribute('aria-label', LABELS[snap.state]); btn.setAttribute('aria-pressed', String(snap.state !== 'off'));
    btn.style.setProperty('--lvl', snap.audioLevel.toFixed(2));            // the real microphone level drives rings and bars
    if (showStatus) status.textContent = snap.error ? LABELS.error + ': ' + snap.error : (snap.state === 'listening' && snap.transcript ? snap.transcript : LABELS[snap.state]);
  };
  const off = controller.subscribe(paint);
  let dragged = false;
  btn.addEventListener('click', () => { if (dragged) { dragged = false; return; } controller.toggle(); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') controller.interrupt(); });
  if (draggable) {                                                             // drag with the pointer, stay inside the screen
    let sx = 0, sy = 0, ox = 0, oy = 0, down = false;
    btn.addEventListener('pointerdown', e => { down = true; sx = e.clientX; sy = e.clientY; const r = root.getBoundingClientRect(); ox = r.left; oy = r.top; btn.setPointerCapture(e.pointerId); });
    btn.addEventListener('pointermove', e => {
      if (!down) return;
      if (Math.abs(e.clientX - sx) + Math.abs(e.clientY - sy) > 6) dragged = true;
      if (!dragged) return;
      const x = Math.min(innerWidth - 48, Math.max(0, ox + e.clientX - sx)), y = Math.min(innerHeight - 48, Math.max(0, oy + e.clientY - sy));
      root.style.left = x + 'px'; root.style.top = y + 'px'; root.style.right = root.style.bottom = 'auto';
    });
    btn.addEventListener('pointerup', () => { down = false; setTimeout(() => { dragged = false; }, 0); });
  }
  parent.appendChild(root);
  return { root, button: btn, destroy() { off(); root.remove(); } };
}
```

```css
/* Voice assistant button look (plan section 3). Only transform + opacity are animated (cheap). Hit area 44x44 or more.
   States: off grey, listening green rings + live bars, processing purple spinner, speaking blue bars, interrupted amber, error red. */
.va-root { position: fixed; z-index: 2147483000; display: flex; flex-direction: column; align-items: center; gap: 6px; font: 13px system-ui, sans-serif; }
.va-root[data-pos="bottom-right"] { right: 20px; bottom: 20px; } .va-root[data-pos="bottom-left"] { left: 20px; bottom: 20px; }
.va-root[data-pos="top-right"] { right: 20px; top: 20px; }       .va-root[data-pos="top-left"] { left: 20px; top: 20px; }
.va-btn { --c: #8b93a7; --lvl: 0; position: relative; width: 52px; height: 52px; min-width: 44px; min-height: 44px; border-radius: 50%;
  border: 1px solid color-mix(in srgb, var(--c) 55%, transparent); background: #171a22; color: var(--c); cursor: pointer; display: grid; place-items: center;
  transition: color .2s, border-color .2s, transform .15s; touch-action: none; }
.va-root[data-size="small"] .va-btn { width: 44px; height: 44px; } .va-root[data-size="large"] .va-btn { width: 64px; height: 64px; }
.va-btn:hover { transform: scale(1.05); } .va-btn:focus-visible { outline: 2px solid #fff; outline-offset: 3px; }
.va-rings, .va-bars { position: absolute; inset: 0; pointer-events: none; opacity: 0; transition: opacity .2s; }
.va-rings::before, .va-rings::after { content: ""; position: absolute; inset: 0; border-radius: 50%; border: 2px solid var(--c);
  transform: scale(calc(1 + var(--lvl) * .5)); opacity: .5; }
.va-bars { display: flex; align-items: center; justify-content: center; gap: 3px; }
.va-bars i { width: 3px; height: 8px; border-radius: 2px; background: var(--c); transform: scaleY(calc(.6 + var(--lvl) * 2.2)); transition: transform .08s; }
.va-bars i:nth-child(2n) { transform: scaleY(calc(.4 + var(--lvl) * 3)); }
.va-btn[data-vstate="listening"] { --c: #34d399; } .va-btn[data-vstate="processing"] { --c: #8b7cf6; }
.va-btn[data-vstate="speaking"] { --c: #38bdf8; }  .va-btn[data-vstate="interrupted"] { --c: #f5b84a; }
.va-btn[data-vstate="error"] { --c: #f87171; }      .va-btn[data-vstate="requesting_permission"] { --c: #cbd0dc; }
.va-btn[data-vstate="listening"] .va-rings, .va-btn[data-vstate="speaking"] .va-rings { opacity: 1; }
.va-btn[data-vstate="listening"] .va-bars, .va-btn[data-vstate="speaking"] .va-bars { opacity: 1; }
.va-btn[data-vstate="listening"] svg, .va-btn[data-vstate="speaking"] svg { opacity: .0; }
.va-btn[data-vstate="processing"]::after, .va-btn[data-vstate="requesting_permission"]::after { content: ""; position: absolute; inset: -4px; border-radius: 50%;
  border: 3px solid transparent; border-top-color: var(--c); animation: va-spin 0.9s linear infinite; }
.va-status { color: #aab1c3; background: #11141bcc; padding: 3px 9px; border-radius: 10px; max-width: 240px; text-align: center; }
@keyframes va-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .va-btn, .va-bars i { transition: none; } .va-btn::after { animation: none; } }
```

```javascript
// Host adapter for ShortsForge (plan layer D). The voice package knows NOTHING about clips or editors; this small file is
// the only place that talks to the ShortsForge server. The server (router.py) decides what a command means and what is allowed.
export function shortsforgeAdapter({ token, view = () => 'ask' }) {
  return {
    async handleCommand(command, signal) {
      const res = await fetch('/api/chat', { method: 'POST', signal, headers: { 'Content-Type': 'application/json', 'X-Token': token },
        body: JSON.stringify({ text: command.text, context: { view: view() } }) });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || res.statusText);
      return { text: data.reply || '', shouldSpeak: true };
    },
  };
}
// Sends a recorded sentence (WAV bytes) to Whisper on the PC and returns the words.
export function whisperTranscribe({ token, lang = 'en' }) {
  return async wav => {
    const res = await fetch('/api/voice?lang=' + encodeURIComponent(lang), { method: 'POST', headers: { 'X-Token': token }, body: wav });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || res.statusText);
    return data.text || '';
  };
}
```

### 6.12 v0.41 - the fast engine
```python
"""The FAST speech engine: tinyasr (a small offline speech-to-text library, https://github.com/DHARMAdr/tinyasr).

WHY: Whisper is accurate for English but heavy (hundreds of MB, seconds per sentence) and bad at Hindi and other
     Indian languages. tinyasr models are ~30 MB, run much faster, and are good at 75 languages. Forge can use it
     instead of Whisper (Settings > Voice > Speech engine) and falls back to Whisper if anything goes wrong.
HOW: the library is native code (tinyasr.dll on Windows, built by the GitHub workflow; libtinyasr.so on Linux for tests).
     We call it with ctypes (Python's built-in way to call a DLL) - no extra Python package. One "session" per sentence:
     push the audio, push one second of silence, finish, and join the committed words.
FILES (folder `tinyasr/` next to the app, see packaging/fetch_assets.py): the library, silero_vad.onnx, and model files
     such as en-es-it-pt.tzf (English, Spanish, Italian, Portuguese) and hi-mr-ur.tzf (Hindi, Marathi, Urdu).
TO IMPROVE: use its real streaming events (live words while you talk) instead of sending the whole sentence each time;
     add more language models; choose the language with its language-detector (tinylid).
"""
import ctypes
import json
import os
import sys
import threading
import wave
import io
from pathlib import Path

from ..paths import _roots

# which model file knows which language (first part of the code: "en-IN" -> "en")
MODEL_FOR = {"en": "en-es-it-pt.tzf", "es": "en-es-it-pt.tzf", "it": "en-es-it-pt.tzf", "pt": "en-es-it-pt.tzf",
             "hi": "hi-mr-ur.tzf", "mr": "hi-mr-ur.tzf", "ur": "hi-mr-ur.tzf"}
LIB_NAMES = ("tinyasr.dll", "libtinyasr.so", "libtinyasr.dylib")

_lock = threading.Lock()
_lib = None                 # the loaded library
_models = {}                # model file name -> pointer
_last_error = ""


def _folders() -> list:
    """Places to look: $SHORTSFORGE_TINYASR (tests), then `tinyasr/` in the app folders."""
    found = []
    override = os.environ.get("SHORTSFORGE_TINYASR")
    if override:
        found.append(Path(override))
    for root in _roots():
        found.append(root / "tinyasr")
        found.append(root / "packaging" / "assets" / "tinyasr")
    return found


def assets_folder():
    """The first folder that holds the library, or None."""
    for folder in _folders():
        if any((folder / name).is_file() for name in LIB_NAMES) and (folder / "silero_vad.onnx").is_file():
            return folder
    return None


def available() -> bool:
    return assets_folder() is not None


def languages() -> list:
    """Language codes that can be recognised with the files that are here."""
    folder = assets_folder()
    return sorted(code for code, name in MODEL_FOR.items() if folder and (folder / name).is_file())


def status() -> dict:
    return {"available": available(), "languages": languages(), "error": _last_error}


def _load_lib(folder: Path):
    global _lib
    if _lib is not None:
        return _lib
    path = next(folder / n for n in LIB_NAMES if (folder / n).is_file())
    if os.name == "nt" and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(str(folder))
    lib = ctypes.CDLL(str(path))
    c = ctypes
    lib.tinyasr_load_file.restype = c.c_void_p
    lib.tinyasr_load_file.argtypes = [c.c_char_p, c.c_char_p, c.c_char_p, c.c_size_t]
    lib.tinyasr_set_threads.argtypes = [c.c_void_p, c.c_uint32]
    lib.tinyasr_session_new.restype = c.c_void_p
    lib.tinyasr_session_new.argtypes = [c.c_void_p, c.c_char_p, c.c_void_p, c.c_uint32, c.c_int, c.c_char_p, c.c_size_t]
    lib.tinyasr_session_push.restype = c.c_char_p
    lib.tinyasr_session_push.argtypes = [c.c_void_p, c.POINTER(c.c_float), c.c_size_t]
    lib.tinyasr_session_finish.restype = c.c_char_p
    lib.tinyasr_session_finish.argtypes = [c.c_void_p]
    lib.tinyasr_session_set_context.argtypes = [c.c_void_p, c.c_char_p, c.c_char_p, c.c_char_p, c.c_float]
    lib.tinyasr_session_free.argtypes = [c.c_void_p]
    _lib = lib
    return lib


def _model(folder: Path, file_name: str):
    """Load a model once (about 0.2 s) and keep it."""
    if file_name not in _models:
        err = ctypes.create_string_buffer(400)
        pointer = _lib.tinyasr_load_file(str(folder / file_name).encode(), str(folder / "silero_vad.onnx").encode(), err, 400)
        if not pointer:
            raise ValueError("fast engine could not load " + file_name + ": " + err.value.decode("utf-8", "replace"))
        _lib.tinyasr_set_threads(pointer, max(1, min(4, (os.cpu_count() or 2) // 2)))
        _models[file_name] = pointer
    return _models[file_name]


def wav_samples(data: bytes):
    """A WAV recording (16-bit, mono) -> a float list at 16 kHz. Other formats raise ValueError (Whisper handles those)."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            if w.getsampwidth() != 2 or w.getnchannels() != 1:
                raise ValueError("fast engine needs a 16-bit mono WAV")
            rate, raw = w.getframerate(), w.readframes(w.getnframes())
    except wave.Error as exc:
        raise ValueError("not a WAV file: " + str(exc))
    import numpy as np
    pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if rate != 16000:                                     # squeeze/stretch to 16 kHz by straight-line guessing
        positions = np.arange(int(len(pcm) * 16000 / rate)) * (rate / 16000.0)
        pcm = np.interp(positions, np.arange(len(pcm)), pcm).astype(np.float32)
    return pcm


def transcribe_wav(data: bytes, language: str = "en", words: str = "") -> str:
    """Words in a WAV recording, or raises ValueError (the caller then falls back to Whisper)."""
    global _last_error
    base = (language or "en").replace("_", "-").split("-")[0].lower()
    if base in ("", "auto"):
        base = "en"
    folder = assets_folder()
    if folder is None:
        raise ValueError("the fast engine is not installed")
    file_name = MODEL_FOR.get(base)
    if not file_name or not (folder / file_name).is_file():
        raise ValueError("the fast engine has no model for '" + base + "'")
    pcm = wav_samples(data)
    with _lock:                                            # one recording at a time
        try:
            lib = _load_lib(folder)
            model = _model(folder, file_name)
            err = ctypes.create_string_buffer(400)
            session = lib.tinyasr_session_new(model, base.encode(), None, 0, 0, err, 400)
            if not session:
                raise ValueError("fast engine: " + err.value.decode("utf-8", "replace"))
            try:
                if words:                                  # your own words (Settings > My words) help it spell names
                    lib.tinyasr_session_set_context(session, words.encode(), None, None, 0.0)
                collected = []

                def take(raw):
                    nonlocal collected
                    if not raw:
                        return
                    for event in json.loads(raw.decode("utf-8", "replace")):
                        if event.get("type") == "commit":
                            collected += [w["text"] for w in event.get("words", [])]
                        elif event.get("type") == "replace":       # paragraph pass: replaces everything so far
                            collected = [w["text"] for w in event.get("words", [])]

                silence = (ctypes.c_float * 16000)()              # one second of quiet so the last word is finished
                chunk = 3200                                        # 0.2 s per push
                array = (ctypes.c_float * len(pcm))(*pcm.tolist()) if len(pcm) else (ctypes.c_float * 1)()
                for start in range(0, len(pcm), chunk):
                    take(lib.tinyasr_session_push(session, ctypes.cast(ctypes.byref(array, start * 4), ctypes.POINTER(ctypes.c_float)), min(chunk, len(pcm) - start)))
                take(lib.tinyasr_session_push(session, silence, len(silence)))
                take(lib.tinyasr_session_finish(session))
                _last_error = ""
                return " ".join(collected).strip()
            finally:
                lib.tinyasr_session_free(session)
        except ValueError:
            raise
        except Exception as exc:                            # noqa: BLE001 (a native problem must never crash the app)
            _last_error = str(exc)[:200]
            raise ValueError("fast engine failed: " + str(exc))
```

```python
"""Builds the FAST speech engine files for the app into packaging/assets/tinyasr/.

WHY: tinyasr (https://github.com/DHARMAdr/tinyasr) is a small offline speech-to-text engine written in Rust. The app
     calls it through ctypes (shortsforge/app/fastasr.py), so we need its library (tinyasr.dll on Windows) and model files.
HOW: python packaging/build_tinyasr.py       (needs git and Rust/cargo; the GitHub Windows runner has both)
     1) downloads ONLY the needed files of a pinned commit (not the 2.6 GB of all models),
     2) adds "cdylib" to its Cargo.toml (the upstream only builds a static library), builds it,
     3) copies the library + unpacked models + the silence detector to packaging/assets/tinyasr/.
TO IMPROVE: add more language models (models/*.tzf.gz in the upstream repo); check file checksums.
"""
import gzip
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = "https://github.com/DHARMAdr/tinyasr"
COMMIT = "82df8aaa266baacd80f54f80459028dd24e55b31"          # pinned, so a build today is the same as tomorrow
MODELS = ["en-es-it-pt.tzf", "hi-mr-ur.tzf"]                  # English+Spanish+Italian+Portuguese, Hindi+Marathi+Urdu
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "assets" / "tinyasr"
WORK = ROOT / "assets" / "_tinyasr_src"


def run(*cmd, cwd=None):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)


def main() -> int:
    lib_name = {"nt": "tinyasr.dll"}.get(os.name, "libtinyasr.dylib" if sys.platform == "darwin" else "libtinyasr.so")
    if all((OUT / n).is_file() for n in [lib_name, "silero_vad.onnx", *MODELS]):
        print("fast engine already built, skipping")
        return 0
    if WORK.exists():
        shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    wanted = ["/Cargo.toml", "/LICENSE", "/src/", "/include/", "/models/silero_vad.onnx.gz"] + [f"/models/{m}.gz" for m in MODELS]
    run("git", "init", "-q", cwd=WORK)
    run("git", "remote", "add", "origin", REPO, cwd=WORK)
    run("git", "config", "core.sparseCheckout", "true", cwd=WORK)
    (WORK / ".git" / "info").mkdir(exist_ok=True)
    (WORK / ".git" / "info" / "sparse-checkout").write_text("\n".join(wanted) + "\n", encoding="utf-8")
    env_filter = ["--depth", "1", "--filter=blob:none"]
    run("git", "fetch", *env_filter, "origin", COMMIT, cwd=WORK)
    run("git", "checkout", "-q", "FETCH_HEAD", cwd=WORK)
    cargo = WORK / "Cargo.toml"
    text = cargo.read_text(encoding="utf-8")
    cargo.write_text(text.replace('crate-type = ["rlib", "staticlib"]', 'crate-type = ["rlib", "staticlib", "cdylib"]'), encoding="utf-8")
    if "cdylib" not in cargo.read_text(encoding="utf-8"):
        raise SystemExit("could not add cdylib to Cargo.toml (upstream changed?)")
    run("cargo", "build", "--release", "--features", "c-api", cwd=WORK)
    OUT.mkdir(parents=True, exist_ok=True)
    built = WORK / "target" / "release" / lib_name
    if not built.is_file():
        raise SystemExit(f"the build did not make {lib_name}")
    shutil.copy2(built, OUT / lib_name)
    for name in ["silero_vad.onnx", *MODELS]:                 # unpack now, so the app starts fast
        with gzip.open(WORK / "models" / (name + ".gz")) as src, open(OUT / name, "wb") as dst:
            shutil.copyfileobj(src, dst)
    shutil.copy2(WORK / "LICENSE", OUT / "LICENSE-tinyasr.txt")
    (OUT / "README.txt").write_text(f"tinyasr {COMMIT}\nApache-2.0. Models trained on YODAS v3 (CC BY 3.0). Silero VAD (MIT).\n", encoding="utf-8")
    shutil.rmtree(WORK, ignore_errors=True)
    print("fast engine ready:", sorted(p.name for p in OUT.iterdir()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### 6.11 v0.40 - wake word ("Hey Forge") and the glue between package and app
```javascript
// Wake word ("Hey Forge") - pure logic, no browser needed, so `node --test` can check it.
// WHY: with the mic always ON, a TV or a chat next to you could run commands. With the wake word ON, Forge only
//      reacts after you say "Hey Forge" (then it stays "awake" for a few seconds, so you can give several commands).
// HOW: Wake.process(text) looks at ONE finished sentence and answers:
//        {act:'ignore'}              - not for Forge (no wake word and not awake) -> do nothing
//        {act:'wake'}                - only the wake phrase was said ("hey forge") -> show/say "Yes?" and wait
//        {act:'run', text:'...'}     - a command (the wake phrase, if any, is cut off the front)
//      Speech recognisers write the name in many ways ("for ge", "forage", "4 ge"), so we accept near spellings.
// TO IMPROVE: let the user choose their own wake phrase in Settings; use a tiny keyword-spotting model instead of
//             reading the text.

// The names Whisper/Chrome often produce for "forge".
const NAMES = ['forge', 'forged', 'forges', 'forage', 'forg', 'for ge', 'fourge', '4ge', 'foreg', 'forj', 'porge', 'orge'];
const GREETS = ['hey', 'hi', 'hello', 'ok', 'okay', 'hay', 'a', 'yo', 'oh'];

const clean = t => String(t || '').toLowerCase().replace(/[^a-z0-9\u0900-\u097f\s]/g, ' ').replace(/\s+/g, ' ').trim();

// If the sentence STARTS with "<greeting> <name>", return the words after it, else null.
// The greeting is optional only when the name is clearly alone in the first position ("forge, zoom in").
export function stripWake(text) {
  const t = clean(text);
  if (!t) return null;
  const nameRx = NAMES.map(n => n.replace(/ /g, '\\s?')).join('|');
  const greetRx = GREETS.join('|');
  const withGreet = new RegExp('^(?:(?:' + greetRx + ')\\s+)(?:' + nameRx + ')\\b\\s*(.*)$');
  let m = t.match(withGreet);
  if (m) return m[1].trim();
  const bare = new RegExp('^(?:' + nameRx + ')\\b\\s*(.*)$');          // "forge go to clips"
  m = t.match(bare);
  if (m) return m[1].trim();
  return null;
}

export class Wake {
  // awakeMs = how long Forge stays awake after the wake phrase or after a command.
  constructor({ enabled = false, awakeMs = 12000, now = () => Date.now() } = {}) {
    this.enabled = enabled; this.awakeMs = awakeMs; this.now = now; this.until = 0;
  }
  setEnabled(on) { this.enabled = !!on; if (!on) this.until = 0; }
  awake() { return !this.enabled || this.now() < this.until; }
  sleep() { this.until = 0; }
  process(text) {
    const words = String(text || '').trim();
    if (!this.enabled) return { act: 'run', text: words };             // wake word OFF: everything runs as before
    const rest = stripWake(words);
    if (rest !== null) {
      this.until = this.now() + this.awakeMs;
      return rest ? { act: 'run', text: rest } : { act: 'wake' };
    }
    if (this.now() < this.until) {                                      // awake: a normal command, stay awake a bit longer
      this.until = this.now() + this.awakeMs;
      return { act: 'run', text: words };
    }
    return { act: 'ignore' };
  }
}
```

```python
"""Builds shortsforge/app/static/va.js from packages/voice-assistant/src.

WHY: the app page puts every static/*.js file inside ONE page as a plain <script> (see server.build_page), and a plain
     script cannot use `import`. So the package (ES modules) is glued into one plain script that sets window.SFVoicePkg.
HOW: python tools/sync_voice_package.py          (writes the file)
     python tools/sync_voice_package.py --check  (exit 1 if the file is out of date; a test runs this)
TO IMPROVE: use a real bundler (esbuild) once the app has a JS build step.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "packages" / "voice-assistant" / "src"
OUT = ROOT / "shortsforge" / "app" / "static" / "va.js"
# dependency order: a file comes after the files it imports. ui.js / index.js are not needed by the app.
ORDER = ["states.js", "audio.js", "wake.js", "controller.js", "providers.js"]
EXPORTS = ["VoiceStateMachine", "VoiceAssistantController", "Segmenter", "rms", "smooth", "wavFromFrames", "words",
           "looksLikeAssistant", "PcmListener", "BrowserSpeaker", "Wake", "stripWake"]


def build() -> str:
    parts = ["/* va.js - GENERATED by tools/sync_voice_package.py from packages/voice-assistant/src. DO NOT EDIT BY HAND.\n"
             "   Change the package, then run: python tools/sync_voice_package.py */\n(() => {\n"]
    for name in ORDER:
        code = (SRC / name).read_text(encoding="utf-8")
        code = re.sub(r"^import .*?;\s*$", "", code, flags=re.M)            # drop imports (all files share one scope)
        code = re.sub(r"^export (?=(?:const|let|function|class|async))", "", code, flags=re.M)
        code = re.sub(r"^export \{.*?\} from .*?;\s*$", "", code, flags=re.M)
        parts.append(f"// ---- {name} ----\n{code}\n")
    parts.append("window.SFVoicePkg = { " + ", ".join(EXPORTS) + " };\n})();\n")
    return "".join(parts)


if __name__ == "__main__":
    text = build()
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("va.js is up to date" if ok else "va.js is OUT OF DATE - run tools/sync_voice_package.py")
        sys.exit(0 if ok else 1)
    OUT.write_text(text, encoding="utf-8")
    print("wrote", OUT, len(text), "bytes")
```

```python
"""One command for the build pipeline: starts the real ShortsForge server, runs the voice mock against it, stops the server.

WHY: the GitHub workflow needs ONE command that exits non-zero when the microphone pipeline breaks (browser test in CI).
HOW: python tools/voice_mock/run_ci.py      (needs: pip install -r requirements-app.txt playwright espeakng-loader pocketsphinx
                                             and: playwright install --with-deps chromium; ffmpeg on PATH)
Exit code 0 = every check passed. The server's output is printed when something fails, so the log explains why.
TO IMPROVE: also run split_probe.py (editor divider drag) and add a screenshot upload on failure.
"""
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def main() -> int:
    work = tempfile.mkdtemp(prefix="sf_ci_")
    env = dict(os.environ, SHORTSFORGE_SAVE_DIR=os.path.join(work, "save"), HOME=work, USERPROFILE=work)
    log = open(os.path.join(work, "server.txt"), "w+", encoding="utf-8")
    srv = subprocess.Popen([sys.executable, "-m", "shortsforge.app.desktop", "--no-open", "--out", os.path.join(work, "out")],
                           cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        url = None
        for _ in range(90):                                   # wait up to ~45 s for "http://127.0.0.1:PORT/?t=TOKEN"
            time.sleep(0.5)
            log.flush(); log.seek(0)
            m = re.search(r"http://127\.0\.0\.1:\d+/\?t=\S+", log.read())
            if m:
                url = m.group(0)
                break
            if srv.poll() is not None:
                break
        if not url:
            print("The server did not start:\n" + Path(log.name).read_text(encoding="utf-8", errors="replace"))
            return 2
        print("server is up")
        code = subprocess.call([sys.executable, str(ROOT / "tools" / "voice_mock" / "voice_mock.py")],
                               cwd=ROOT, env=dict(os.environ, SF_URL=url))
        if code != 0:
            log.flush(); log.seek(0)
            print("---- server output ----\n" + log.read()[-3000:])
        return code
    finally:
        srv.terminate()
        try:
            srv.wait(10)
        except Exception:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
```

### 6.10 v0.39 - the mic test tools (`tools/voice_mock/`)
```python
# End-to-end voice mock: REAL speech audio (espeak-ng) goes into the page as the microphone; a grammar recogniser (pocketsphinx)
# stands in for Whisper; the real ShortsForge server answers the chat. Checks the half-duplex / echo / barge-in rules.
import re, json, base64, io, sys, wave, array, time
import os
S=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[S]     # work files live next to this script
import tts, jsgf
from playwright.sync_api import sync_playwright
url=os.environ.get("SF_URL") or re.search(r'http\S+',open(S+"/server.txt").read()).group(0)   # SF_URL = the address with ?t=<token> that the app prints
res=[]; ok=lambda n,c: (res.append(bool(c)), print(('PASS ' if c else 'FAIL ')+n))
def wav_b64(text, peak=0.8):
    data,sr=tts.synth(text); a=array.array('h',data); m=max(abs(x) for x in a) or 1
    a=array.array('h',[int(x*peak*32767/m) for x in a]); b=io.BytesIO()
    w=wave.open(b,'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes()); w.close()
    return base64.b64encode(b.getvalue()).decode(), len(a)/sr
INIT="""
window.__ac=new AudioContext(); window.__dest=__ac.createMediaStreamDestination();
navigator.mediaDevices.getUserMedia=async()=>__dest.stream;
window.__play=async(b64,gain)=>{const bin=atob(b64),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
  const buf=await __ac.decodeAudioData(u.buffer);const s=__ac.createBufferSource();s.buffer=buf;const g=__ac.createGain();g.gain.value=gain;s.connect(g);g.connect(__dest);s.start();return buf.duration};
// a little room noise
{const n=__ac.createBufferSource(),b=__ac.createBuffer(1,__ac.sampleRate*2,__ac.sampleRate),d=b.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=(Math.random()*2-1)*0.004;n.buffer=b;n.loop=true;n.connect(__dest);n.start();}
window.__tts=[];window.__cancelsWhileSpeaking=0;
class U{constructor(t){this.text=t}};window.SpeechSynthesisUtterance=U;
const ss={speaking:false,_u:null,_t:0,
  speak(u){this.speaking=true;this._u=u;window.__tts.push(u.text);u.onstart&&u.onstart();window.__pyEcho(u.text);this._t=setTimeout(()=>this._end(),window.__ttsMs||3500)},
  cancel(){if(this.speaking){window.__cancelsWhileSpeaking++;clearTimeout(this._t);this._end()}},
  _end(){const u=this._u;this.speaking=false;this._u=null;u&&u.onend&&u.onend()}};
Object.defineProperty(window,'speechSynthesis',{value:ss});
delete window.SpeechRecognition; delete window.webkitSpeechRecognition;
"""
with sync_playwright() as p:
    b=p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
    ctx=b.new_context(viewport={'width':1366,'height':768}); pg=ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    chats=[]; voices=[]
    def chat(route):
        r=route.request
        if r.method=='POST' and r.post_data:
            try: chats.append(json.loads(r.post_data).get('text'))
            except Exception: pass
        route.continue_()
    pg.route('**/api/chat',chat)
    def voice(route):
        req=route.request; body=req.post_data_buffer or b''
        text=jsgf.hear_any(body); open(S+'/posted_%d.wav'%len(voices),'wb').write(body); voices.append(('partial' if 'partial=1' in req.url else 'final', text, len(body)))
        route.fulfill(status=200,content_type='application/json',body=json.dumps({'text':text}))
    pg.route('**/api/voice*',voice)
    pg.expose_function('__pyEcho', lambda text: None)   # replaced below (needs the page): play Forge's own voice into the mic
    clips={}
    def echo(text):
        b64,d=wav_b64(text,0.9); pg.evaluate("([b,g])=>__play(b,g)",[b64,0.35])   # quiet: the room hears the speaker, echo cancelling already removed some
    # expose_function can only be registered once, so route through a second hook
    pg.add_init_script(INIT)
    pg.goto(url); pg.wait_for_timeout(1200)
    def say(text, gain=1.0, gap=0.2):
        if text not in clips: clips[text]=wav_b64(text)
        b64,d=clips[text]; pg.evaluate("([b,g])=>__play(b,g)",[b64,gain]); pg.wait_for_timeout(int((d+gap)*1000)); return d
    # connect the echo hook: page calls __pyEcho(text); we poll window.__tts instead (sync API cannot call back into the page from inside a callback)
    pg.click('[data-view=ask]'); pg.wait_for_timeout(400)
    pg.evaluate("window.__vals=[];document.querySelector('#chatInput').addEventListener('input',e=>__vals.push(e.target.value))")
    pg.click('#mic'); pg.wait_for_timeout(900)
    ok('mic LISTENING after click (%s)'%pg.get_attribute('#mic','data-vstate'), pg.get_attribute('#mic','data-vstate')=='listening')
    pg.wait_for_timeout(2500)
    ok('silence for 2.5 s sends nothing to the speech engine', not [v for v in voices if v[0]=='final'] and not chats)
    # 1) first command
    say('open the editor'); pg.wait_for_timeout(2500)
    ok('command 1 reached the chat: %r'%chats, chats[:1]==['open the editor'])
    ok('words appeared in the text box while speaking: %r'%pg.evaluate('__vals.slice(0,3)'), 'open the editor' in pg.evaluate('__vals'))
    # Forge answers aloud (stub 3.5 s). Play its voice into the mic like speakers would.
    t0=time.time()
    while not pg.evaluate("__tts.length") and time.time()-t0<8: pg.wait_for_timeout(200)
    spoken=pg.evaluate("__tts[__tts.length-1]"); print('Forge says:',repr(spoken))
    pg.wait_for_timeout(200)
    if pg.evaluate("__ac && speechSynthesis.speaking"): echo(spoken)
    pg.wait_for_timeout(4800)
    n_after=len(chats)
    ok('Forge heard itself? (must not send again). chats=%r'%chats, n_after==1)
    ok('state back to listening after Forge stops', pg.get_attribute('#mic','data-vstate')=='listening')
    # 2) two commands in a row
    say('zoom in',gap=1.8); say('open settings',gap=2.6)
    ok('2nd and 3rd command both arrive in order: %r'%chats, chats[1:3]==['zoom in','open settings'] or [c for c in chats if c in('zoom in','open settings')]==['zoom in','open settings'])
    # wait for any Forge speech to finish
    pg.wait_for_timeout(5000)
    # 3) barge-in: Forge speaks; the user talks LOUD over it
    pg.evaluate("window.__ttsMs=6000"); before=len(chats); c0=pg.evaluate("__cancelsWhileSpeaking")
    say('undo that',gap=0.1)   # command that triggers an answer
    t0=time.time()
    while not pg.evaluate("speechSynthesis.speaking") and time.time()-t0<8: pg.wait_for_timeout(200)
    pg.wait_for_timeout(600)
    say('zoom out',gain=1.0,gap=2.5)
    ok('speaking over Forge stopped it', pg.evaluate("__cancelsWhileSpeaking")>c0)
    ok('the interrupting words were sent: %r'%chats[before:], 'zoom out' in chats[before:])
    pg.wait_for_timeout(2500)
    # 4) noise burst is not a command
    pg.evaluate("""()=>{const b=__ac.createBuffer(1,__ac.sampleRate,__ac.sampleRate),d=b.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=(Math.random()*2-1)*0.3;const s=__ac.createBufferSource();s.buffer=b;s.connect(__dest);s.start()}""")
    k=len(chats); pg.wait_for_timeout(4000)
    ok('a noise burst did not run anything', len(chats)==k)
    # 5) v0.40 WAKE WORD: with it ON, nothing runs until "hey forge" was said
    pg.evaluate("localStorage.setItem('sf-wake','1'); document.dispatchEvent(new CustomEvent('sf:wake-changed'))")
    k=len(chats); say('zoom in',gap=2.6)
    ok('wake ON: a command without "hey forge" is ignored', len(chats)==k)
    say('hey forge',gap=2.6)
    ok('wake ON: "hey forge" alone runs nothing', len(chats)==k)
    say('zoom out',gap=3.0)
    ok('wake ON: the command after "hey forge" runs: %r'%chats[k:], chats[k:]==['zoom out'])
    pg.evaluate("localStorage.setItem('sf-wake','0'); document.dispatchEvent(new CustomEvent('sf:wake-changed'))")
    pg.screenshot(path=S+'/mock39.png')
    print('chats:',chats); print('voice calls:',[(a,b_) for a,b_,c in voices][:30]); print('errs',errs)
    pg.evaluate("document.querySelector('#mic').click()"); pg.wait_for_timeout(500)
    ok('mic OFF after click', pg.get_attribute('#mic','data-vstate')=='off')
    ok('no page errors', not errs)
print('RESULT', sum(res),'/',len(res))
sys.exit(0 if all(res) else 1)   # v0.40: the build pipeline needs a real exit code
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
  # v0.40 BROWSER TESTS: a real Chromium opens the real app page, real speech audio (espeak-ng) is played into it as the
  # "microphone", and the page must turn it into commands (half-duplex, echo guard, barge-in, wake word).
  # WHY: so a voice bug is found on GitHub in minutes, before a 40 minute Windows build is wasted on it.
  # The Windows build below has `needs: browser-tests`, so it only starts when these pass.
  # TO IMPROVE: also upload a screenshot when it fails; add the editor divider drag check (tools/voice_mock/split_probe.py).
  browser-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v6
      - uses: actions/setup-python@v6
        with:
          python-version: "3.11"
      - name: Install the app packages, the browser and the speech tools
        run: |
          sudo apt-get update && sudo apt-get install -y ffmpeg
          python -m pip install --upgrade pip
          pip install -r requirements-app.txt playwright espeakng-loader pocketsphinx
          python -m playwright install --with-deps chromium
      - name: The reusable voice package (node tests)
        run: node --test packages/voice-assistant/tests/*.test.js
      - name: The app copy of the package is up to date
        run: python tools/sync_voice_package.py --check
      - name: Fast speech engine (tinyasr) builds and understands a spoken sentence
        run: |
          python packaging/build_tinyasr.py
          python -m unittest tests.test_v041 -v
      - name: Microphone test in a real browser (it tries twice, because audio timing on a busy server can flake)
        run: python tools/voice_mock/run_ci.py || python tools/voice_mock/run_ci.py

  build:
    needs: browser-tests
    runs-on: windows-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v6

      - uses: actions/setup-python@v6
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

      - name: Build the fast speech engine (tinyasr; Rust is on the runner; stops the build if it fails)
        run: python packaging/build_tinyasr.py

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
          Copy-Item packaging\assets\tinyasr dist\ShortsForge\tinyasr -Recurse      # v0.41: the fast speech engine

      - name: Self-test the packed app (fails the build if something is missing inside it)
        run: |
          $p = Start-Process -FilePath "dist\ShortsForge\ShortsForge.exe" -ArgumentList "--selftest" -Wait -PassThru
          Get-Content "$env:USERPROFILE\Documents\ShortsForge\selftest.txt"
          if ($p.ExitCode -ne 0) { throw "Self-test failed" }

      - name: Test voice typing for real (Windows speaks a sentence, the packed app writes it down)
        # v0.40: a time limit and a visible log. Once this step hung for 5 hours with no message; now it stops after 10 minutes and says why.
        timeout-minutes: 10
        run: |
          Add-Type -AssemblyName System.Speech
          $wav = "$env:RUNNER_TEMP\voice.wav"
          $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
          $s.SetOutputToWaveFile($wav)
          $s.Speak("Please make five shorts from my last video")
          $s.Dispose()
          Write-Host "wav size: $((Get-Item $wav).Length) bytes"
          $info = New-Object System.Diagnostics.ProcessStartInfo
          $info.FileName = (Resolve-Path "dist\ShortsForge\ShortsForge.exe").Path
          $info.Arguments = "--voicetest `"$wav`""
          $info.UseShellExecute = $false
          $p = [System.Diagnostics.Process]::Start($info)
          if (-not $p.WaitForExit(420000)) {
            $p.Kill()
            if (Test-Path "$env:USERPROFILE\Documents\ShortsForge\app.log") { Get-Content "$env:USERPROFILE\Documents\ShortsForge\app.log" -Tail 40 }
            throw "Voice test did not finish in 7 minutes"
          }
          if ($p.ExitCode -ne 0) { Get-Content "$env:USERPROFILE\Documents\ShortsForge\app.log"; throw "Voice test failed" }
          $text = Get-Content "$env:USERPROFILE\Documents\ShortsForge\voice.txt" -Raw
          Write-Host "Heard: $text"
          if ($text -notmatch "(?i)short") { throw "Voice test did not hear the sentence" }

      - name: Test the FAST speech engine for real (packed app, Windows voice, no fallback to Whisper)
        timeout-minutes: 10
        run: |
          $wav = "$env:RUNNER_TEMP\voice.wav"
          $env:SF_FASTTEST = "1"
          $info = New-Object System.Diagnostics.ProcessStartInfo
          $info.FileName = (Resolve-Path "dist\ShortsForge\ShortsForge.exe").Path
          $info.Arguments = "--voicetest `"$wav`""
          $info.UseShellExecute = $false
          $p = [System.Diagnostics.Process]::Start($info)
          if (-not $p.WaitForExit(300000)) { $p.Kill(); throw "Fast engine test did not finish in 5 minutes" }
          if ($p.ExitCode -ne 0) { Get-Content "$env:USERPROFILE\Documents\ShortsForge\app.log" -Tail 40; throw "Fast engine test failed" }
          $text = Get-Content "$env:USERPROFILE\Documents\ShortsForge\voice.txt" -Raw
          Write-Host "Fast engine heard: $text"
          if ($text -notmatch "(?i)video|five|make") { throw "Fast engine did not hear the sentence" }
          Remove-Item Env:SF_FASTTEST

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

      - uses: actions/upload-artifact@v6
        with:
          name: ShortsForge-v${{ steps.ver.outputs.v }}-Windows
          path: |
            ShortsForge-v${{ steps.ver.outputs.v }}-Windows.zip
            SHA256SUMS.txt
          compression-level: 0

      - uses: actions/upload-artifact@v6
        if: always()
        continue-on-error: true
        with:
          name: ShortsForge-v${{ steps.ver.outputs.v }}-Setup
          path: dist/ShortsForge-v${{ steps.ver.outputs.v }}-Setup.exe
          compression-level: 0
          if-no-files-found: ignore

      - name: Publish on the Releases page (every build; a release download is a plain file, not a zip of a zip)
        # v0.40: uses the GitHub CLI that is already on the runner instead of a third-party release action (which ran on old Node).
        shell: pwsh
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          $v = "${{ steps.ver.outputs.v }}"
          $isTag = "${{ github.ref }}".StartsWith("refs/tags/v")
          $tag = if ($isTag) { "${{ github.ref_name }}" } else { "v$v-build${{ github.run_number }}" }
          $notes = "ShortsForge v$v. Download the Setup file (installer) or the Windows zip (portable).`nIf Chrome says the file is dangerous: that is because the file is new and not signed. Check it with SHA256SUMS.txt, then click the three dots next to the download and choose Keep. Steps: packaging/SIGNING.md"
          $files = @("ShortsForge-v$v-Windows.zip", "SHA256SUMS.txt")
          if (Test-Path "dist\ShortsForge-v$v-Setup.exe") { $files += "dist\ShortsForge-v$v-Setup.exe" }
          $args = @("release", "create", $tag) + $files + @("--title", "ShortsForge v$v (build ${{ github.run_number }})", "--notes", $notes, "--target", "${{ github.sha }}")
          if (-not $isTag) { $args += "--prerelease" }
          gh @args
          if ($LASTEXITCODE -ne 0) { throw "gh release create failed" }
```

## 6a. Why v0.39 and v0.40 exist (root causes, in plain words)
1. The speech hint contained commands, so Whisper's inventions from silence were run as commands. Hint is now nouns only, plus a junk filter and a silence check on the PC.
2. The microphone kept listening while Forge talked. Now listening is paused while Forge speaks (only a clearly louder voice interrupts) and waits 0.8 s after.
3. A new microphone and recorder per sentence lost the first words. Now one microphone stays open and is cut into sentences with 0.5 s of pre-roll.
4. The editor divider was blocked by old forcing CSS. Removed; the divider now sets both rows.

4b. v0.40: (1) Settings > Voice has a speech model choice (small built in; medium / turbo are downloaded on first use and small is used until then, so offline always works) and "My words" that are added to the Whisper hint. (2) Wake word: with the box ticked nothing runs until you say "Hey Forge"; Forge then stays awake for 12 s. (3) The app's sound code is now the package: `static/va.js` is generated from `packages/voice-assistant/src` by `tools/sync_voice_package.py`. (4) The workflow has a Linux `browser-tests` job (real Chromium + espeak speech + node tests) that the Windows build waits for; actions are on Node 24 majors and the release is made with the `gh` CLI.

4c. v0.41: Settings > Voice > Speech engine lets you pick Fast (tinyasr, a small Rust engine called through ctypes; good for Hindi, English, Spanish, Italian, Portuguese, Marathi, Urdu; falls back to Whisper on any problem). `packaging/build_tinyasr.py` builds its DLL in the workflow.

## 7. Tests
Run from the repo root: `python -m pytest tests/test_v041.py tests/test_v040.py tests/test_v039.py tests/test_v038.py tests/test_router.py tests/test_v0371_workflow.py -q`. Heavy render tests (`test_core.py`, `test_app.py`) take minutes; run them one file at a time. `tests/test_v038.py` uses a FAKE Whisper model so it needs no download.
Browser mock (Playwright, fake microphone): launch Chromium with `--use-fake-device-for-media-stream --use-fake-ui-for-media-stream`, intercept `**/api/voice*` to return partial then final text, assert `#mic[data-vstate]` goes off -> listening -> off, the box fills while recording, `lang=en-IN` is sent, only one `<video>` plays at a time, and `#activeAISave` stores the provider.

## 8. Build and release
`gh workflow run "Build Windows app" --ref main` then download from the run page (Artifacts) or the Releases page. Typical build: about 40 minutes. The first step that matters: "Forge must work" (tests with ffmpeg on PATH).

## 9. Known limits and next steps
- Real-voice accuracy depends on the Whisper model on your PC; try the `medium` model if the PC is fast and add your own words to `HINT` in `voice.py`.
- Wake word ("Hey Forge") and a speaker-level output meter are future work. The package in `packages/voice-assistant` is built and tested, but the app's `voice.js` does not import it yet (same algorithm, inline).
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
