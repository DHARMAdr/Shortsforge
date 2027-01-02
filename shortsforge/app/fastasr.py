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
