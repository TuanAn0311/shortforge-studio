"""Bundle a working local VieNeu CPU installation into ShortForge (Windows)."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    args = parser.parse_args()
    repo = args.repo.resolve()
    python = repo / ".venv/Scripts/python.exe"
    info = json.loads(subprocess.check_output([str(python), "-c",
        "import sys,json;from huggingface_hub.constants import HF_HUB_CACHE;print(json.dumps([sys.base_prefix,HF_HUB_CACHE]))"], text=True))
    target = ROOT / "runtime/vieneu"
    target.mkdir(parents=True, exist_ok=True)
    print("Copying Python runtime...", flush=True)
    shutil.copytree(info[0], target / "python", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    print("Copying installed dependencies...", flush=True)
    packages = target / "python/Lib/site-packages"
    shutil.copytree(repo / ".venv/Lib/site-packages", packages, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "__editable__*"))
    vendor = ROOT / "vendor/vieneu"
    shutil.copytree(repo / "src", vendor / "src", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("LICENSE", "README.md", "pyproject.toml", "uv.lock"):
        if (repo / name).is_file():
            shutil.copy2(repo / name, vendor / name)
    revision = subprocess.check_output(["git", "-c", f"safe.directory={repo.as_posix()}", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    (vendor / "UPSTREAM.json").write_text(json.dumps({"source": "https://github.com/pnnbao97/VieNeu-TTS",
        "revision": revision, "license": "Apache-2.0", "local_changes": False}, indent=2), encoding="utf-8")
    # Copy real snapshot files; do not leave symlinks into the user's cache.
    print("Copying cached models...", flush=True)
    for name in ("models--pnnbao-ump--VieNeu-TTS-v3-Turbo", "models--OpenMOSS-Team--MOSS-Audio-Tokenizer-Nano-ONNX"):
        source = Path(info[1]) / name
        for sub in ("refs", "snapshots"):
            if (source / sub).exists():
                shutil.copytree(source / sub, target / "huggingface/hub" / name / sub, dirs_exist_ok=True)
    print("Bundle ready: " + str(target), flush=True)


if __name__ == "__main__":
    main()
