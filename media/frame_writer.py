"""Bounded frame streaming and atomic video outputs."""
import subprocess
import tempfile
from core.storage import temporary_output as temporary_video


def write_rgb_video(frames, path, *, width, height, fps, encoding,
                    on_progress=None, total_frames=0, error_message="FFmpeg dựng hình thất bại"):
    source = iter(frames)
    try:
        with temporary_video(path) as temporary, tempfile.TemporaryFile() as errors:
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                   "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", *encoding, temporary]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=errors)
            try:
                for index, frame in enumerate(source):
                    if len(frame) != width * height * 3:
                        raise ValueError("Kích thước frame RGB không hợp lệ.")
                    proc.stdin.write(frame)
                    if on_progress and (index % 15 == 0 or index + 1 == total_frames):
                        on_progress(index + 1, total_frames)
                proc.stdin.close()
                if proc.wait(timeout=120) != 0:
                    raise RuntimeError(error_message)
            except BaseException:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                raise
            finally:
                if not proc.stdin.closed:
                    try:
                        proc.stdin.close()
                    except OSError:
                        pass
    finally:
        close = getattr(source, "close", None)
        if close:
            close()
