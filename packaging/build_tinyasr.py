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
