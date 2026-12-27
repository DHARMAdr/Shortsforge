# -*- mode: python ; coding: utf-8 -*-
"""
ShortsForge.mac.spec - the recipe that packs ShortsForge into a Mac app (ShortsForge.app).

WHY it exists:
    A Mac app must be built ON a Mac (GitHub gives a free one: see .github/workflows/build-macos.yml).
    This is the Windows recipe (ShortsForge.spec) with two changes: no .exe icon, and a BUNDLE
    step that wraps the result into a double-clickable .app.

HOW it works:
    - Same data files and same hidden-library list as the Windows spec (we import nothing from it,
      the list is simply repeated so each file can be read on its own).
    - ffmpeg, the speech model and the AI engine are copied into the .app by the workflow
      AFTER packing (folders bin/ llama/ models/ next to the program inside the .app).

HONEST LIMITS:
    - Written from the PyInstaller docs and run by the GitHub Mac build; it was NOT tried on a real Mac by
      the author. If the build fails, the log of that run says which library to add to the list.
    - The app is not signed with an Apple Developer ID, so Mac shows a warning the first time:
      right-click the app -> Open (see PROJECT.md).

HOW TO IMPROVE:
    - Sign + notarize with an Apple Developer account so the warning goes away.
    - Build a universal2 app (Intel + Apple chip) instead of arm64 only.
"""

import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas = [
    (os.path.join(ROOT, "shortsforge", "app", "static"), "shortsforge/app/static"),
    (os.path.join(ROOT, "shortsforge", "games"), "shortsforge/games"),
    (os.path.join(ROOT, "shortsforge", "viral_profile.json"), "shortsforge"),
]
binaries, hiddenimports = [], []

for package in ("faster_whisper", "ctranslate2", "av", "onnxruntime", "tokenizers",
                "huggingface_hub", "cv2", "webview", "yt_dlp", "numpy", "segno", "spellchecker"):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
    except Exception as error:                      # a missing optional library is not fatal
        print(f"[spec] skipped {package}: {error}")

hiddenimports += ["PIL", "PIL.Image", "shortsforge.cli", "shortsforge.pipeline", "shortsforge.calibrate",
                  "shortsforge.learn_profile", "shortsforge.llm"]
hiddenimports += collect_submodules("shortsforge")   # v0.37: pack EVERY file of our own, also ones imported late

a = Analysis(
    [os.path.join(ROOT, "shortsforge_app.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "matplotlib", "pandas", "scipy", "PyQt5", "PyQt6", "PySide2", "PySide6",
              "IPython", "notebook", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ShortsForge", console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="ShortsForge")

icns = os.path.join(ROOT, "packaging", "icon.icns")      # made by the workflow from icon.png
app = BUNDLE(
    coll,
    name="ShortsForge.app",
    icon=icns if os.path.exists(icns) else None,
    bundle_identifier="com.dharmadr.shortsforge",
    info_plist={
        "CFBundleName": "ShortsForge",
        "CFBundleDisplayName": "ShortsForge",
        "NSHighResolutionCapable": True,
        "NSMicrophoneUsageDescription": "ShortsForge uses the microphone only for voice typing.",
        "LSMinimumSystemVersion": "12.0",
    },
)
