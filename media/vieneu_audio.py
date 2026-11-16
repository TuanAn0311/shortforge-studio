"""Isolated CPU VieNeu adapter with engine/voice/rate/timing-aware caches."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading

_lock = threading.Lock()
ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/vieneu"
RUNTIME = ROOT / "runtime/vieneu"


def voice_options(settings):
    """Read preset labels without loading the model or making network calls."""
    path = VENDOR / "src/vieneu/assets/voices_v3_turbo.json"
    try:
        presets = json.loads(path.read_text(encoding="utf-8"))["presets"]
        ordered = sorted(presets.items(), key=lambda item: (item[1].get("featured") is None,
                                                           item[1].get("featured") or 0))
        return [{"id": name, "label": name + (" — " + entry["description"] if entry.get("description") else "")}
                for name, entry in ordered]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def synthesize(scenes, work, settings):
    from media.audio import probe_duration
    from media.speech_text import visible_words
    repo = VENDOR
    python = RUNTIME / "python/python.exe"
    if not python.is_file():
        raise RuntimeError("Thiếu bộ tạo giọng tích hợp trong runtime/vieneu. Hãy khôi phục bộ cài ShortForge.")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Không tìm thấy FFmpeg")
    rate = settings.default_rate.strip()
    if not re.fullmatch(r"[+-]\d+%", rate):
        raise ValueError("Tốc độ giọng cần có dạng +0%, +10% hoặc -5%")
    speed = 1 + int(rate[:-1])/100
    if not .5 <= speed <= 2:
        raise ValueError("VieNeu hỗ trợ tốc độ từ -50% đến +100%")
    folder = Path(work).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    items, targets = {}, []
    for scene in scenes:
        voice = scene.get("voice") or settings.vieneu_voice
        text = scene["voice_text"]
        key = hashlib.sha256(json.dumps(["shortforge-vieneu-turbo-fp32-v2", voice, rate,
                           settings.vieneu_word_timing, text], ensure_ascii=False).encode()).hexdigest()[:20]
        path, words_path = folder / f"vn_{key}.wav", folder / f"vn_{key}.words.json"
        targets.append((scene, path, words_path))
        valid = False
        if path.is_file() and words_path.is_file():
            try:
                valid = isinstance(json.loads(words_path.read_text(encoding="utf-8")), list) and probe_duration(path) > 0
            except (ValueError, OSError, subprocess.SubprocessError):
                pass
        if not valid:
            items[key] = dict(text=text, voice=voice, path=str(path), words_path=str(words_path))
    if items:
        worker = Path(__file__).resolve().parents[1] / "scripts/vieneu_worker.py"
        with _lock:
            handle, name = tempfile.mkstemp(suffix=".json", dir=folder)
            try:
                with os.fdopen(handle, "w", encoding="utf-8") as stream:
                    json.dump(dict(items=list(items.values()), speed=speed, ffmpeg=ffmpeg,
                                   word_timing=settings.vieneu_word_timing), stream, ensure_ascii=False)
                env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
                env["PYTHONPATH"] = str(VENDOR / "src")
                env.pop("PYTHONHOME", None)
                env["HF_HOME"] = str(RUNTIME / "huggingface")
                env["HF_HUB_CACHE"] = str(RUNTIME / "huggingface/hub")
                # All installed model files can load offline, avoiding metadata requests
                # on every scene run. Whisper's first model download stays opt-in.
                if not settings.vieneu_word_timing:
                    env["HF_HUB_OFFLINE"] = "1"
                result = subprocess.run([str(python), str(worker), name], cwd=repo, env=env,
                                        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
                if result.returncode:
                    raise RuntimeError("VieNeu tạo giọng thất bại: " + result.stderr[-1800:])
            finally:
                Path(name).unlink(missing_ok=True)
    for scene, path, words_path in targets:
        scene["_audio"] = str(path)
        scene["_words"] = visible_words(json.loads(words_path.read_text(encoding="utf-8")))
        scene["duration"] = probe_duration(path) + settings.pad
