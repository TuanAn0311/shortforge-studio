"""Cached video posters sampled just before the intro finishes."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import threading

from core.pipeline import safe_child

_slots = threading.Semaphore(2)


def thumbnail(filename: str, settings, *, width: int = 360) -> Path:
    if width not in (360, 720, 1080):
        raise ValueError("Kích thước thumbnail phải là 360, 720 hoặc 1080.")
    video = safe_child(settings.output_path, filename)
    if video.suffix.lower() != ".mp4" or not video.is_file():
        raise ValueError("Không tìm thấy video.")
    job = safe_child(settings.jobs_path, video.stem)
    script = job / "script.json"
    intro = job / "work" / "intro.mp4"
    version = [video.stat().st_mtime_ns, video.stat().st_size,
               script.stat().st_mtime_ns if script.exists() else 0,
               intro.stat().st_mtime_ns if intro.exists() else 0]
    key = hashlib.sha256(json.dumps([filename, version, width, "intro-end-v4"]).encode()).hexdigest()[:24]
    folder = settings.output_path / ".thumbnails"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{key}.jpg"
    with _slots:
        if target.is_file():
            return target
        duration = 2.5 if not script.exists() else 0.0
        try:
            cfg = json.loads(script.read_text(encoding="utf-8"))
            title = cfg.get("title") or {}
            if title.get("text"):
                duration = float(title.get("duration") if title.get("duration") is not None else 2.5)
        except (OSError, ValueError, TypeError):
            pass
        if duration > 0 and intro.is_file():
            try:
                probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                        "-of", "default=noprint_wrappers=1:nokey=1", str(intro)],
                                       capture_output=True, text=True, timeout=10, check=True)
                duration = float(probe.stdout.strip())
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
        # Both intro styles fade out over their final 0.30–0.35 seconds.
        # Sample the last fully visible frame instead of the faded final frame.
        at = max(0.0, duration - 0.38) if math.isfinite(duration) else 0.0
        fd, name = tempfile.mkstemp(suffix=".jpg", dir=folder)
        os.close(fd)
        temporary = Path(name)
        try:
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{at:.3f}",
                            "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(temporary)],
                           capture_output=True, timeout=30, check=True)
            if not temporary.stat().st_size:
                raise ValueError("Video không có khung hình tại cuối intro.")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    return target
