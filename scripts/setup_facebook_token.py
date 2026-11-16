"""Exchange a saved user token, verify the Page token, and save without printing secrets."""
from __future__ import annotations

import json
import re
from pathlib import Path
import sys

from dotenv import dotenv_values, set_key
import requests

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
VERSION = "v27.0"
REQUIRED = {"pages_show_list", "pages_read_engagement", "pages_manage_posts"}


def setup() -> dict:
    values = dotenv_values(ENV, interpolate=False)
    def require(key):
        value = str(values.get(key) or "").strip()
        if not value:
            raise RuntimeError(f"Thiếu {key} trong .env")
        return value
    app_id, secret, page_id = require("FB_APP_ID"), require("FB_APP_SECRET"), require("FB_PAGE_ID")
    if not app_id.isdecimal() or not page_id.isdecimal():
        raise RuntimeError("FB_APP_ID và FB_PAGE_ID phải là ID số.")
    if not re.fullmatch(r"[0-9a-fA-F]{32}", secret):
        raise RuntimeError("FB_APP_SECRET chưa đúng định dạng App Secret (32 ký tự hex). Sao chép lại từ Cài đặt > Cơ bản của đúng ứng dụng Meta; không dùng access token ở đây.")
    initial = str(values.get("FB_USER_TOKEN") or values.get("FB_PAGE_TOKEN") or "").strip()
    if not initial:
        raise RuntimeError("Thiếu FB_USER_TOKEN hoặc FB_PAGE_TOKEN trong .env")
    app_token = app_id + "|" + secret

    def get(path, token, params=None):
        try:
            response = requests.get(f"https://graph.facebook.com/{VERSION}/{path}", params=params or {},
                                    headers={"Authorization": "Bearer " + token}, timeout=(10, 40))
            result = response.json()
        except (requests.RequestException, ValueError):
            raise RuntimeError("Không gọi được Facebook; kiểm tra mạng. Không in URL vì có thể chứa token.") from None
        if not response.ok or not isinstance(result, dict) or result.get("error"):
            error = result.get("error", {}) if isinstance(result, dict) else {}
            raise RuntimeError(f"Facebook từ chối bước {path}: mã {error.get('code')}, mã phụ {error.get('error_subcode')}. Kiểm tra token, App ID và App Secret.")
        return result

    def debug(token):
        data = get("debug_token", app_token, {"input_token": token}).get("data", {})
        if not data.get("is_valid"):
            raise RuntimeError("Token đầu vào đã hết hạn hoặc bị thu hồi. Tạo lại User token ở bước 2 và lưu vào FB_USER_TOKEN trong .env.")
        if str(data.get("app_id")) != app_id:
            raise RuntimeError("Token không thuộc FB_APP_ID. Chọn đúng ứng dụng trong Graph API Explorer.")
        return data

    info = debug(initial)
    page_token = initial
    if info.get("type") == "USER":
        long_token = get("oauth/access_token", app_token, {"grant_type": "fb_exchange_token",
                            "client_id": app_id, "client_secret": secret, "fb_exchange_token": initial}).get("access_token")
        if not long_token:
            raise RuntimeError("Facebook không trả User token dài hạn.")
        params = {"fields": "id,name,access_token,tasks", "limit": 100}
        page_token = None
        for _ in range(100):
            result = get("me/accounts", long_token, params)
            for page in result.get("data", []):
                if str(page.get("id")) == page_id:
                    page_token = page.get("access_token")
                    break
            if page_token or not result.get("paging", {}).get("next"):
                break
            after = result.get("paging", {}).get("cursors", {}).get("after")
            if not after or after == params.get("after"):
                break
            params["after"] = after
        if not page_token:
            raise RuntimeError("Không thấy FB_PAGE_ID trong me/accounts. Cấp lại quyền cho đúng Page rồi thử lại.")
        info = debug(page_token)
    elif info.get("type") != "PAGE":
        raise RuntimeError("Cần User token hoặc Page token; token hiện tại thuộc loại khác.")

    if info.get("type") != "PAGE":
        raise RuntimeError("Token nhận được không phải PAGE; chưa lưu vào .env.")
    identity = get("me", page_token, {"fields": "id"})
    if str(identity.get("id")) != page_id:
        raise RuntimeError("Page token không khớp FB_PAGE_ID; chưa lưu vào .env.")
    scopes = set(info.get("scopes", []))
    missing = REQUIRED - scopes
    if missing:
        raise RuntimeError("Token thiếu quyền: " + ", ".join(sorted(missing)))
    if info.get("expires_at") != 0:
        raise RuntimeError("Page token vẫn có hạn. Cần User token mới ở FB_USER_TOKEN để đổi qua luồng dài hạn; chưa thay token đang lưu.")
    set_key(str(ENV), "FB_PAGE_TOKEN", page_token, quote_mode="always")
    return {key: info.get(key) for key in ("is_valid", "expires_at", "data_access_expires_at", "type", "profile_id", "scopes")}


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        print(json.dumps(setup(), ensure_ascii=False, indent=2))
        print("Đã xác minh và lưu Page token vào .env; không in token.")
    except Exception as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        raise SystemExit(1)
