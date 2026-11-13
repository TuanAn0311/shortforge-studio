from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
SETTINGS_FILE = BASE_DIR / "settings.json"
ENV_FILE = BASE_DIR / ".env"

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

    # Âm thanh & Thư mục
    music_dir: str = "music"
    bgm_vol: float = 0.3
    sfx_dir: str = "sfx"
    sfx_vol: float = 0.5
    jobs_dir: str = "jobs"
    output_dir: str = "output"
    render_mode: str = "visual"   # "visual", "stick" (người que), hoặc "cream" (nền kem)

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
            valid_names = {f.name for f in fields(Settings)}
            for k, v in raw.items():
                if k in valid_names and v is not None:
                    setattr(s, k, v)
        except (OSError, json.JSONDecodeError):
            pass
    return s


def save_settings(updates: dict[str, Any]) -> Settings:
    current = load_settings()
    if updates.get("clear_anthropic_key"):
        current.anthropic_api_key = ""
    if updates.get("clear_openai_key"):
        current.openai_api_key = ""

    valid_fields = {f.name: f for f in fields(Settings)}
    for k, v in updates.items():
        if k not in valid_fields:
            continue
        if k in ("anthropic_api_key", "openai_api_key"):
            if isinstance(v, str) and v.strip():
                setattr(current, k, v.strip())
            continue
        cur_val = getattr(current, k)
        if isinstance(cur_val, bool):
            setattr(current, k, bool(v))
        elif isinstance(cur_val, int):
            setattr(current, k, int(v))
        elif isinstance(cur_val, float):
            setattr(current, k, float(v))
        else:
            setattr(current, k, str(v).strip() if isinstance(v, str) else v)

    if current.ai_provider not in AI_PROVIDERS:
        current.ai_provider = "anthropic"

    SETTINGS_FILE.write_text(
        json.dumps(asdict(current), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return current
