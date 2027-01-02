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
