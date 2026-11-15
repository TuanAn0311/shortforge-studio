"""Write RGB frames to a video with a silent stereo audio track."""
from __future__ import annotations

from collections.abc import Iterable
import os
import subprocess


def write_silent_video(frames: Iterable[bytes], path, duration: float, *,
                       width: int, height: int, fps: int, crf: int = 20,
                       audio_bitrate: str | None = None,
                       error_message: str = "ffmpeg tạo video thô thất bại") -> None:
    raw = str(path) + ".raw.mp4"
    try:
        cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium",
               "-crf", str(crf), raw]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        try:
            for frame in frames:
                proc.stdin.write(frame)
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError(error_message)
        except BaseException:
            proc.kill()
            proc.wait()
            raise
        finally:
            if not proc.stdin.closed:
                try:
                    proc.stdin.close()
                except OSError:
                    pass

        cmd = ["ffmpeg", "-y", "-i", raw, "-f", "lavfi",
               "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{duration:.3f}",
               "-shortest", "-c:v", "copy", "-c:a", "aac"]
        if audio_bitrate is not None:
            cmd.extend(["-b:a", audio_bitrate])
        subprocess.run([*cmd, str(path)], check=True, capture_output=True)
    finally:
        try:
            os.remove(raw)
        except OSError:
            pass
