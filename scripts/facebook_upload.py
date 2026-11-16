"""Upload a rendered ShortForge video to a Facebook Page.

Draft is the default. Publishing requires --publish or --schedule.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv, dotenv_values
import requests


ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)
GRAPH_VERSION = "v27.0"
CREDENTIALS_FILE = ROOT / ".env"


def facebook_credentials() -> tuple[str, str]:
    """Read saved credentials on demand, so a running Studio sees .env changes."""
    values = dotenv_values(CREDENTIALS_FILE, interpolate=False) if CREDENTIALS_FILE.is_file() else {}
    def value(name):
        return str(values[name] or "").strip() if name in values else os.getenv(name, "").strip()
    return value("FB_PAGE_ID"), value("FB_PAGE_TOKEN")


class FacebookPermanentError(RuntimeError):
    pass


class FacebookUncertainError(RuntimeError):
    pass


def upload_thumbnail(video: Path) -> Path:
    """Use the same intro frame as Studio, at upload resolution."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from dataclasses import replace
    from core.config import load_settings
    from media.thumbnails import thumbnail
    settings = replace(load_settings(), output_dir=str(video.resolve().parent))
    try:
        return thumbnail(video.name, settings, width=1080)
    except Exception:
        raise RuntimeError("Không trích được ảnh cuối intro. Kiểm tra FFmpeg và video, rồi thử lại; video chưa được gửi.") from None


def upload_video(video: Path, description: str, *, page_id: str, token: str,
                 publish_at: int | None = None, publish: bool = False,
                 thumbnail_path: Path | None = None) -> dict:
    if not video.is_file() or video.stat().st_size == 0:
        raise ValueError(f"Không tìm thấy video hợp lệ: {video}")
    if not page_id.isdecimal() or not token.strip():
        raise ValueError("Cần FB_PAGE_ID và FB_PAGE_TOKEN hợp lệ trong .env")
    if publish and publish_at is not None:
        raise ValueError("Chọn --publish hoặc --schedule, không dùng cả hai")
    if publish_at is not None and not 600 <= publish_at - time.time() <= 180 * 86400:
        raise ValueError("Lịch đăng phải cách hiện tại từ 10 phút đến 6 tháng")
    cover = Path(thumbnail_path) if thumbnail_path is not None else upload_thumbnail(video)
    if not cover.is_file() or not cover.stat().st_size:
        raise ValueError("Không tạo được thumbnail; dừng gửi để tránh đăng video thiếu ảnh bìa.")

    data = {"description": description, "published": "true" if publish else "false"}
    if publish_at is None and not publish:
        data["unpublished_content_type"] = "DRAFT"
    elif publish_at is not None:
        data.update(unpublished_content_type="SCHEDULED",
                    scheduled_publish_time=str(publish_at))

    url = f"https://graph-video.facebook.com/{GRAPH_VERSION}/{page_id}/videos"
    for attempt in range(3):
        try:
            with ExitStack() as stack:
                source = stack.enter_context(video.open("rb"))
                image = stack.enter_context(cover.open("rb"))
                mime = "image/png" if cover.suffix.lower() == ".png" else "image/jpeg"
                response = requests.post(url, data=data, files={"source": (video.name, source, "video/mp4"),
                                                               "thumb": (cover.name, image, mime)},
                                         headers={"Authorization": f"Bearer {token}"}, timeout=(20, 900))
            break
        except requests.ConnectTimeout:
            if attempt == 2:
                raise FacebookUncertainError("Không kết nối được Facebook sau 3 lần; kiểm tra mạng.") from None
            time.sleep(2 ** attempt)
        except requests.RequestException as exc:
            raise FacebookUncertainError(f"Kết nối Facebook chưa rõ kết quả: {type(exc).__name__}") from None
    try:
        result = response.json()
    except ValueError:
        raise FacebookUncertainError(f"Facebook trả về dữ liệu không hợp lệ (HTTP {response.status_code})") from None
    if not response.ok:
        error = result.get("error", {}) if isinstance(result, dict) else {}
        code = error.get("code", response.status_code) if isinstance(error, dict) else response.status_code
        message = error.get("message", "Lỗi không xác định") if isinstance(error, dict) else "Lỗi không xác định"
        if response.status_code >= 500:
            raise FacebookUncertainError(f"Facebook lỗi máy chủ (HTTP {response.status_code}); kiểm tra Page trước khi thử lại.")
        raise FacebookPermanentError(f"Facebook từ chối video (mã {code}): {message}")
    return result


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Tải video ShortForge lên Facebook Page (mặc định: bản nháp)")
    parser.add_argument("video", type=Path, help="Đường dẫn file .mp4 trong output/")
    parser.add_argument("--caption", type=Path, help="File caption; mặc định là file .txt cùng tên video")
    parser.add_argument("--thumbnail", type=Path, help="Ảnh bìa tùy chọn; mặc định lấy khung cuối intro")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish", action="store_true", help="Đăng công khai ngay")
    mode.add_argument("--schedule", type=int, metavar="UNIX_SECONDS", help="Đặt lịch bằng Unix timestamp")
    args = parser.parse_args()
    caption_path = args.caption or args.video.with_suffix(".txt")
    if not caption_path.is_file():
        parser.error(f"Không tìm thấy caption: {caption_path}")
    try:
        page_id, token = facebook_credentials()
        result = upload_video(args.video, caption_path.read_text(encoding="utf-8").strip(),
                              page_id=page_id, token=token,
                              publish_at=args.schedule, publish=args.publish, thumbnail_path=args.thumbnail)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    status = "đã đăng" if args.publish else "đã đặt lịch" if args.schedule else "đã tạo nháp"
    print(f"Video {status}; ID: {result.get('id') or result.get('video_id') or 'không có'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
