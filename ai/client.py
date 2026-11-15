from __future__ import annotations

import json
import re
import time
from typing import Any

import anthropic
import openai

from core.config import Settings, load_settings


class FatalAIError(RuntimeError):
    """Lỗi không thể tự khắc phục khi retry (hết credit, sai API key, sai model...)."""


def _check_api_key(value: str, label: str) -> None:
    if value and (not value.isascii() or any(ord(char) < 33 or ord(char) == 127 for char in value)):
        raise FatalAIError(
            f"{label} chứa ký tự không hợp lệ cho HTTP header. "
            "Hãy xóa nội dung mẫu và nhập API key thật (chỉ ký tự ASCII) trong Cài đặt."
        )


def parse_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    idx = cleaned.find("{")
    if idx == -1:
        raise ValueError("phản hồi không chứa JSON")

    decoder = json.JSONDecoder()
    obj, _ = decoder.raw_decode(cleaned[idx:])
    if not isinstance(obj, dict):
        raise ValueError("JSON gốc phải là object")
    return obj


def _call_anthropic(
    system: str,
    user: str,
    model: str,
    settings: Settings,
    max_tokens: int,
    tools: list[dict[str, Any]] | None,
) -> str:
    api_key = settings.effective_anthropic_key()
    if not api_key:
        raise FatalAIError("Thiếu ANTHROPIC_API_KEY. Hãy nhập API key trong Cài đặt hoặc file .env.")

    _check_api_key(api_key, "ANTHROPIC_API_KEY")
    client = anthropic.Anthropic(api_key=api_key)
    kwargs: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    if tools:
        kwargs["tools"] = tools

    try:
        resp = client.messages.create(**kwargs)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.BadRequestError, anthropic.NotFoundError) as e:
        raise FatalAIError(f"Lỗi Anthropic API: {e}") from e

    return "".join(
        getattr(b, "text", "")
        for b in resp.content
        if getattr(b, "type", "") == "text"
    )


def _call_openai_compatible(
    system: str,
    user: str,
    model: str,
    settings: Settings,
    max_tokens: int,
) -> str:
    api_key = settings.effective_openai_key()
    base_url = settings.effective_openai_base_url() or None
    if not api_key and not base_url:
        raise FatalAIError("Thiếu OPENAI_API_KEY (hoặc Base URL cho local LLM). Hãy cấu hình trong Cài đặt.")

    _check_api_key(api_key, "OPENAI_API_KEY")
    client = openai.OpenAI(api_key=api_key or "local", base_url=base_url)
    try:
        resp = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
    except (openai.AuthenticationError, openai.PermissionDeniedError, openai.BadRequestError, openai.NotFoundError) as e:
        raise FatalAIError(f"Lỗi OpenAI-compatible API: {e}") from e

    msg = resp.choices[0].message
    return msg.content or ""


def ask_json(
    system: str,
    user: str,
    model: str,
    max_tokens: int = 2500,
    tools: list[dict[str, Any]] | None = None,
    retries: int = 3,
    settings: Settings | None = None,
) -> dict[str, Any]:
    s = settings or load_settings()
    last: Exception | None = None

    for i in range(retries):
        try:
            if s.ai_provider == "openai_compatible":
                text = _call_openai_compatible(system, user, model, s, max_tokens)
            else:
                text = _call_anthropic(system, user, model, s, max_tokens, tools)
            return parse_json(text)
        except FatalAIError:
            raise
        except (
            anthropic.APIConnectionError,
            anthropic.RateLimitError,
            anthropic.InternalServerError,
            openai.APIConnectionError,
            openai.RateLimitError,
            openai.InternalServerError,
        ) as e:
            last = e
            time.sleep(2 ** i * 2)
        except ValueError as e:
            last = e

    raise RuntimeError(f"gọi AI thất bại sau {retries} lần: {last}")
