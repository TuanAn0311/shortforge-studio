from __future__ import annotations

import json
import os
import math
import re
import threading
from functools import wraps
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
SETTINGS_FILE = BASE_DIR / "settings.json"
ENV_FILE = BASE_DIR / ".env"
_settings_lock = threading.RLock()


def _serialized_save(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        with _settings_lock:
            return function(*args, **kwargs)
    return wrapped

if ENV_FILE.exists():
    load_dotenv(ENV_FILE, override=False)
else:
    load_dotenv(override=False)


AI_PROVIDERS = ("anthropic", "openai_compatible")

VOICE_OPTIONS = [
    {"id": "vi-VN-HoaiMyNeural", "label": "Hoài My (Nữ - Miền Bắc)"},
    {"id": "vi-VN-NamMinhNeural", "label": "Nam Minh (Nam - Miền Bắc)"},
    {"id": "en-US-JennyNeural", "label": "Jenny (English US - Female)"},
    {"id": "en-US-GuyNeural", "label": "Guy (English US - Male)"},
]


@dataclass
class Settings:
    """Cấu hình tập trung cho toàn bộ hệ thống."""

    # AI
    ai_provider: str = "anthropic"
    model_write: str = "claude-sonnet-5-5"
    model_review: str = "claude-haiku-5-5"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = ""
    use_web_search: bool = False
    max_attempts: int = 3

    # Thời lượng & Giọng đọc
    min_sec: int = 30
    max_sec: int = 60
    words_per_sec: float = 3.2
    pad: float = 0.4
    default_voice: str = "vi-VN-HoaiMyNeural"
    default_rate: str = "+0%"
    tts_engine: str = "edge"
    vieneu_voice: str = "Mai Anh"
    vieneu_word_timing: bool = False

    # Âm thanh & Thư mục
    music_dir: str = "music"
    bgm_vol: float = 0.3
    sfx_dir: str = "sfx"
    sfx_vol: float = 0.5
    jobs_dir: str = "jobs"
    output_dir: str = "output"
    render_mode: str = "visual"   # "visual", "stick" (người que), hoặc "cream" (nền kem)
    default_mascot: str = "cu-thong-minh"
    scene_transition: str = "none"
    transition_duration: float = 0.24
    video_encoder: str = "libx264"
    render_workers: int = 1
    export_sync_dir: str = ""
    webhook_enabled: bool = False
    webhook_url: str = ""
    webhook_kind: str = "generic"
    public_base_url: str = ""
    auto_publish_enabled: bool = False
    auto_max_posts_per_day: int = 3
    auto_min_gap_hours: float = 2.0
    auto_banned_keywords: str = ""

    def resolve(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (BASE_DIR / p)

    @property
    def music_path(self) -> Path:
        return self.resolve(self.music_dir)

    @property
    def sfx_path(self) -> Path:
        return self.resolve(self.sfx_dir)

    @property
    def jobs_path(self) -> Path:
        return self.resolve(self.jobs_dir)

    @property
    def output_path(self) -> Path:
        return self.resolve(self.output_dir)

    def effective_anthropic_key(self) -> str:
        return (self.anthropic_api_key or os.environ.get("ANTHROPIC_API_KEY", "")).strip()

    def effective_openai_key(self) -> str:
        return (self.openai_api_key or os.environ.get("OPENAI_API_KEY", "")).strip()

    def effective_openai_base_url(self) -> str:
        return (self.openai_base_url or os.environ.get("OPENAI_BASE_URL", "")).strip()

    def to_public_dict(self) -> dict[str, Any]:
        """Trả về dict an toàn cho UI (ẩn API key thật)."""
        data = asdict(self)
        ak = self.effective_anthropic_key()
        ok = self.effective_openai_key()
        data["anthropic_api_key"] = ""
        data["openai_api_key"] = ""
        data["has_webhook_url"] = bool(self.webhook_url)
        data["webhook_url"] = ""
        data["has_anthropic_key"] = bool(ak)
        data["has_openai_key"] = bool(ok)
        data["anthropic_key_hint"] = _mask_key(ak)
        data["openai_key_hint"] = _mask_key(ok)
        return data


def _mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:5]}...{key[-4:]}"


def load_settings() -> Settings:
    s = Settings()
    if SETTINGS_FILE.exists():
        try:
            raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("Cấu hình phải là JSON object.")
            valid_names = {f.name for f in fields(Settings)}
            for k, v in raw.items():
                if k in valid_names and v is not None:
                    default = getattr(s, k)
                    if isinstance(default, bool):
                        valid = isinstance(v, bool)
                    elif isinstance(default, int):
                        valid = type(v) is int
                    elif isinstance(default, float):
                        valid = type(v) in (int, float) and math.isfinite(v)
                    else:
                        valid = isinstance(v, str)
                    if not valid:
                        raise ValueError("Kiểu dữ liệu cấu hình không hợp lệ.")
                    setattr(s, k, v)
        except (OSError, ValueError):
            raise ValueError("Không đọc được settings.json. Khôi phục bản sao cấu hình hoặc sửa JSON trước khi chạy; file chưa bị thay đổi.") from None
    return s


@_serialized_save
def save_settings(updates: dict[str, Any]) -> Settings:
    if not isinstance(updates, dict):
        raise ValueError("Cài đặt phải là JSON object")
    current = load_settings()
    if updates.get("clear_anthropic_key"):
        current.anthropic_api_key = ""
    if updates.get("clear_openai_key"):
        current.openai_api_key = ""
    if updates.get("clear_webhook_url"):
        current.webhook_url = ""

    valid_fields = {f.name: f for f in fields(Settings)}
    for k, v in updates.items():
        if k not in valid_fields:
            continue
        if k in ("anthropic_api_key", "openai_api_key", "webhook_url"):
            if not isinstance(v, str):
                raise ValueError(f"{k} phải là chuỗi")
            if isinstance(v, str) and v.strip():
                if k in ("anthropic_api_key", "openai_api_key") and (
                    not v.strip().isascii() or any(ord(char) < 33 or ord(char) == 127 for char in v.strip())
                ):
                    raise ValueError(f"{k} phải là API key thật, chỉ gồm ký tự ASCII; không nhập văn bản hướng dẫn")
                setattr(current, k, v.strip())
            continue
        cur_val = getattr(current, k)
        if isinstance(cur_val, bool):
            if not isinstance(v, bool):
                raise ValueError(f"{k} phải là true/false")
            setattr(current, k, v)
        elif isinstance(cur_val, int):
            if isinstance(v, bool) or isinstance(v, float) and not v.is_integer():
                raise ValueError(f"{k} phải là số nguyên")
            setattr(current, k, int(v))
        elif isinstance(cur_val, float):
            number = float(v)
            if not math.isfinite(number):
                raise ValueError(f"{k} phải là số hữu hạn")
            setattr(current, k, number)
        else:
            if not isinstance(v, str):
                raise ValueError(f"{k} phải là chuỗi")
            setattr(current, k, v.strip())

    if current.ai_provider not in AI_PROVIDERS:
        current.ai_provider = "anthropic"
    if current.tts_engine not in ("edge", "vieneu"):
        raise ValueError("TTS engine phải là edge hoặc vieneu")

    from media.encoding import ENCODERS
    from media.render_engine import TRANSITIONS
    from media.mascots import safe_name
    from urllib.parse import urlsplit
    if current.openai_base_url:
        parts = urlsplit(current.openai_base_url)
        if parts.scheme not in ("http", "https") or not parts.netloc or parts.username or parts.password:
            raise ValueError("Base URL cần địa chỉ HTTP/HTTPS hợp lệ và không chứa thông tin đăng nhập")
    safe_name(current.default_mascot)
    if current.render_mode not in ("visual", "stick", "cream"):
        raise ValueError("Kiểu render không hợp lệ")
    if current.video_encoder not in (*ENCODERS, "auto"):
        raise ValueError("Encoder không hợp lệ")
    if current.scene_transition not in TRANSITIONS:
        raise ValueError("Chuyển cảnh không hợp lệ")
    if not 1 <= current.render_workers <= 4 or not 0.05 <= current.transition_duration <= 1:
        raise ValueError("Số tiến trình cần từ 1–4, chuyển cảnh từ 0.05–1 giây")
    if current.webhook_kind not in ("generic", "discord"):
        raise ValueError("Loại webhook không hợp lệ")
    if not 1 <= current.auto_max_posts_per_day <= 12:
        raise ValueError("Giới hạn đăng mỗi ngày phải từ 1 đến 12")
    if not 0.5 <= current.auto_min_gap_hours <= 24:
        raise ValueError("Khoảng cách bài đăng phải từ 0.5 đến 24 giờ")
    if current.webhook_url and (urlsplit(current.webhook_url).scheme != "https" or not urlsplit(current.webhook_url).netloc):
        raise ValueError("Webhook phải dùng HTTPS")
    if current.public_base_url and urlsplit(current.public_base_url).scheme not in ("http", "https"):
        raise ValueError("URL tải video phải dùng HTTP/HTTPS")
    if current.words_per_sec <= 0 or current.pad < 0:
        raise ValueError("Tốc độ đọc phải dương, khoảng nghỉ không âm")
    if not 1 <= current.min_sec <= current.max_sec <= 600:
        raise ValueError("Thời lượng cần từ 1 đến 600 giây, tối thiểu không vượt tối đa")
    if not 1 <= current.max_attempts <= 10:
        raise ValueError("Số lần thử lại cần từ 1 đến 10")
    if not 0 <= current.bgm_vol <= 1 or not 0 <= current.sfx_vol <= 1:
        raise ValueError("Âm lượng cần từ 0 đến 1")
    if not re.fullmatch(r"[+-]\d+%", current.default_rate):
        raise ValueError("Tốc độ giọng cần dạng +0%, +10% hoặc -5%")

    from core.storage import write_json
    write_json(SETTINGS_FILE, asdict(current))
    return current
