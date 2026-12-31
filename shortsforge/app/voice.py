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
    if wav_is_silent(data):
        return ""                                      # silence: do not ask Whisper (it would invent words)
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
