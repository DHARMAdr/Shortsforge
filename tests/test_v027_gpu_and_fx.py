"""
test_v027_gpu_and_fx.py - the guarded GPU encoder switch and the effects catalogue.

WHY: a missing GPU must never break an export. These tests use a fake ffmpeg answer, so they check the
     fallback LOGIC only (no real graphics card was available when this was written).
"""
import subprocess
from pathlib import Path

from shortsforge import editor


def _reset(monkeypatch, env):
    monkeypatch.setattr(editor, "_GPU_OK", None)
    if env is None:
        monkeypatch.delenv("SHORTSFORGE_GPU", raising=False)
    else:
        monkeypatch.setenv("SHORTSFORGE_GPU", env)


def test_default_is_cpu_encoder_with_the_old_quality(monkeypatch):
    _reset(monkeypatch, None)
    assert editor._vcodec(20, "medium") == ["-c:v", "libx264", "-preset", "medium", "-crf", "20"]


def test_switched_on_but_no_gpu_falls_back(monkeypatch):
    _reset(monkeypatch, "1")
    monkeypatch.setattr(editor.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, b"", b"no nvenc"))
    assert editor._vcodec(20, "medium")[1] == "libx264"


def test_switched_on_and_gpu_works_uses_nvenc(monkeypatch):
    _reset(monkeypatch, "1")
    monkeypatch.setattr(editor.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, b"", b""))
    args = editor._vcodec(20, "medium")
    assert args[:2] == ["-c:v", "h264_nvenc"] and "-cq" in args


def test_ffmpeg_missing_is_not_a_crash(monkeypatch):
    _reset(monkeypatch, "1")
    def boom(*a, **k): raise FileNotFoundError("ffmpeg")
    monkeypatch.setattr(editor.subprocess, "run", boom)
    assert editor.gpu_available() is False


def test_effects_catalogue_lists_every_export_effect():
    doc = (Path(__file__).resolve().parent.parent / "docs" / "EFFECTS-CATALOGUE.md").read_text(encoding="utf-8")
    for name in editor.EFFECTS + editor.TRANSITIONS:
        assert name in doc, name
