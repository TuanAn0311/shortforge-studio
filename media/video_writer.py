"""Write RGB frames to a video with a silent stereo audio track."""
from __future__ import annotations

from collections.abc import Iterable
import os
from pathlib import Path
import tempfile
from media.frame_writer import write_rgb_video, temporary_video
import subprocess


def write_silent_video(frames: Iterable[bytes], path, duration: float, *,
                       width: int, height: int, fps: int, crf: int = 20,
                       audio_bitrate: str | None = None,
                       error_message: str = "ffmpeg tạo video thô thất bại") -> None:
    fd, raw = tempfile.mkstemp(prefix=Path(path).stem + "-", suffix=".raw.mp4", dir=Path(path).parent)
    os.close(fd)
    try:
        write_rgb_video(frames, raw, width=width, height=height, fps=fps,
                        encoding=["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", str(crf)],
                        error_message=error_message)
        with temporary_video(path) as temporary:
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", raw, "-f", "lavfi",
                   "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{duration:.3f}",
                   "-shortest", "-c:v", "copy", "-c:a", "aac"]
            if audio_bitrate is not None:
                cmd.extend(["-b:a", audio_bitrate])
            subprocess.run([*cmd, temporary], check=True, capture_output=True, timeout=120)
    finally:
        Path(raw).unlink(missing_ok=True)
