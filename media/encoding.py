"""Select an encoder by actually opening it, rather than trusting ffmpeg -encoders."""
from __future__ import annotations

from functools import lru_cache
import subprocess

ENCODERS = ("libx264", "h264_nvenc", "h264_qsv", "h264_amf")


def encoder_args(name: str) -> list[str]:
    options = {
        "libx264": ["-preset", "medium", "-crf", "20"],
        "h264_nvenc": ["-preset", "p4", "-rc", "vbr", "-cq", "20", "-b:v", "0"],
        "h264_qsv": ["-preset", "medium", "-global_quality", "20"],
        "h264_amf": ["-quality", "balanced", "-rc", "cqp", "-qp_i", "20", "-qp_p", "20"],
    }
    if name not in options:
        raise ValueError("Encoder không hợp lệ")
    return ["-c:v", name, *options[name], "-pix_fmt", "yuv420p"]


@lru_cache(maxsize=4)
def encoder_available(name: str) -> bool:
    try:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=1080x1920:r=30",
             "-frames:v", "1", *encoder_args(name), "-f", "null", "-"],
            capture_output=True, timeout=15,
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def select_encoder(requested: str = "libx264") -> str:
    if requested == "auto":
        return next((enc for enc in ENCODERS[1:] if encoder_available(enc)), "libx264")
    if requested not in ENCODERS:
        raise ValueError("Encoder không hợp lệ")
    if requested != "libx264" and not encoder_available(requested):
        raise RuntimeError(f"{requested} không khả dụng. Kiểm tra GPU/driver hoặc chọn CPU/Tự động.")
    return requested
