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
        data = json.loads(cleaned, parse_constant=_invalid_number)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    idx = cleaned.find("{")
    if idx == -1:
        raise ValueError("phản hồi không chứa JSON")

    decoder = json.JSONDecoder(parse_constant=_invalid_number)
    obj, _ = decoder.raw_decode(cleaned[idx:])
    if not isinstance(obj, dict):
        raise ValueError("JSON gốc phải là object")
    return obj


def _invalid_number(value):
    raise ValueError("AI trả về số không hữu hạn.")


def _provider_error(provider, error):
    # Provider messages can include a rejected API key or credential-bearing URL.
    status = getattr(error, 'status_code', None)
    summary = f"{provider}: {type(error).__name__}" + (f" (HTTP {status})" if status else '')
    if status in (401, 403):
        return summary + ". Kiểm tra API key và quyền truy cập model trong Cài đặt."
    if status == 404:
        return summary + ". Kiểm tra tên model và Base URL."
    if status == 429:
        return summary + ". Kiểm tra quota/Billing và giới hạn request của project API; nếu còn quota, hãy đợi trước khi thử lại."
    if status and status >= 500:
        return summary + ". Nhà cung cấp đang gặp lỗi máy chủ."
    names, cause = set(), error
    for _ in range(8):
        if cause is None:
            break
        names.add(type(cause).__name__)
        cause = cause.__cause__
    if 'UnsupportedProtocol' in names:
        return summary + ". Base URL thiếu giao thức HTTP/HTTPS hoặc không hợp lệ; kiểm tra Cài đặt."
    if names & {'SSLCertVerificationError', 'SSLError'}:
        return summary + ". Không xác minh được TLS; kiểm tra chứng chỉ/proxy, không tắt xác minh SSL."
    if names & {'gaierror'}:
        return summary + ". Không phân giải được DNS; kiểm tra mạng và Base URL."
    if any('Timeout' in name for name in names):
        return summary + ". Hết thời gian chờ; kiểm tra mạng hoặc tình trạng nhà cung cấp."
    if names & {'APIConnectionError', 'ConnectError'}:
        return summary + ". Không kết nối được; kiểm tra mạng, proxy và Base URL."
    return summary


def _quota_exhausted(error):
    body = getattr(error, 'body', None)
    if not isinstance(body, dict):
        return False
    detail = body.get('error', body)
    if not isinstance(detail, dict):
        return False
    exhausted = ('insufficient_quota', 'billing_hard_limit_reached', 'billing_not_active')
    return detail.get('code') in exhausted or detail.get('type') in exhausted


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
    client = anthropic.Anthropic(api_key=api_key, timeout=120, max_retries=0)
    kwargs: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    if tools:
        kwargs["tools"] = tools

    try:
        with client:
            resp = client.messages.create(**kwargs)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError, anthropic.BadRequestError, anthropic.NotFoundError) as e:
        raise FatalAIError(_provider_error("Anthropic", e)) from None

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
    # An empty OPENAI_BASE_URL in .env is inherited by the SDK as a relative URL.
    # Supply the real default explicitly so an empty setting means OpenAI.
    options = dict(api_key=api_key or "local", timeout=120, max_retries=0,
                   base_url=base_url or "https://api.openai.com/v1")
    client = openai.OpenAI(**options)
    try:
        with client:
            resp = client.chat.completions.create(
                model=model,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
    except (openai.AuthenticationError, openai.PermissionDeniedError, openai.BadRequestError, openai.NotFoundError) as e:
        raise FatalAIError(_provider_error("OpenAI-compatible", e)) from None

    if not resp.choices:
        raise ValueError("AI không trả về nội dung.")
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
            if _quota_exhausted(e):
                raise FatalAIError("AI hết quota hoặc hạn mức thanh toán (HTTP 429). Kiểm tra Billing/Usage của tài khoản API; hệ thống đã dừng retry.") from None
            last = RuntimeError(_provider_error('AI', e))
            if i + 1 < retries:
                time.sleep(2 ** i * 2)
        except ValueError as e:
            last = e

    raise RuntimeError(f"gọi AI thất bại sau {retries} lần: {last}")
