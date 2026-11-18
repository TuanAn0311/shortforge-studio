"""Validated Web operations on the Facebook posting queue."""
from __future__ import annotations

import os
import subprocess
import time as clock_time
from functools import lru_cache
from datetime import date, datetime, time, timedelta
from pathlib import Path

from scripts import schedule as q
from scripts.facebook_upload import FacebookPermanentError, FacebookUncertainError, facebook_credentials

TZ = q.TZ
MIN_LEAD = q.MIN_LEAD
HORIZON = q.SUBMIT_HORIZON


def occupies_slot(item: dict) -> bool:
    return item.get("status") in ("pending", "scheduled", "submitting", "needs_review", "failed")


class PostingError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def output_video(filename: str) -> Path:
    if not isinstance(filename, str) or Path(filename).name != filename or not filename.lower().endswith(".mp4"):
        raise PostingError("invalid_video", "Tên video không hợp lệ.")
    path = (q.OUT_DIR / filename).resolve()
    if path.parent != q.OUT_DIR.resolve() or not path.is_file():
        raise PostingError("invalid_video", "Video phải nằm trong thư mục output/.")
    return path


def parse_time(value: str, *, now: datetime | None = None) -> datetime:
    try:
        dt = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise PostingError("invalid_time", "Giờ đăng phải là ISO 8601 có offset +07:00.") from None
    if dt.utcoffset() != timedelta(hours=7):
        raise PostingError("invalid_time", "Giờ đăng phải dùng múi giờ GMT+7.")
    now = now or datetime.now(TZ)
    if dt < now + MIN_LEAD:
        raise PostingError("too_soon", "Giờ đăng phải cách hiện tại ít nhất 15 phút.")
    if dt > now + HORIZON:
        raise PostingError("too_far", "Chỉ xếp lịch trong 30 ngày tới.")
    return dt


def _items() -> list[dict]:
    return q.load_queue()


def list_posts() -> list[dict]:
    with q.queue_lock():
        return [dict(item, idx=i, video=Path(item["video"]).name)
                for i, item in enumerate(_items())]


@lru_cache(maxsize=512)
def _duration(path: str, mtime_ns: int, size: int) -> float | None:
    """File version is part of the key so replacements invalidate cached metadata."""
    try:
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "default=noprint_wrappers=1:nokey=1", path],
                               capture_output=True, text=True, timeout=8)
        return round(float(probe.stdout.strip()), 1) if probe.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def sources() -> list[dict]:
    with q.queue_lock():
        known = {Path(item["video"]).name for item in _items()}
    result = []
    for path in sorted(q.OUT_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        if path.name in known or not path.with_suffix(".txt").is_file():
            continue
        caption = path.with_suffix(".txt").read_text(encoding="utf-8").strip()
        stat = path.stat()
        duration = _duration(str(path.resolve()), stat.st_mtime_ns, stat.st_size)
        result.append({"filename": path.name, "duration_sec": duration,
                       "created_at": datetime.fromtimestamp(stat.st_mtime, TZ).isoformat(),
                       "caption_preview": caption[:180]})
    return result


def status() -> dict:
    page_id, token = facebook_credentials()
    return {"configured": bool(page_id and token),
            "min_lead_min": 15, "horizon_days": 30, "timezone": "Asia/Ho_Chi_Minh"}


def preview(videos: list[str], start_date: str, slots: list[str], skip_weekends: bool) -> list[dict]:
    if not videos or not isinstance(videos, list) or len(videos) > 100 or len(set(videos)) != len(videos):
        raise PostingError("invalid_videos", "Chọn từ 1 đến 100 video khác nhau.")
    try:
        day = date.fromisoformat(start_date)
        parsed_slots = sorted({time.fromisoformat(s) for s in slots})
    except (TypeError, ValueError):
        raise PostingError("invalid_rule", "Ngày bắt đầu hoặc khung giờ không hợp lệ.") from None
    if not parsed_slots or len(parsed_slots) > 12:
        raise PostingError("invalid_rule", "Chọn từ 1 đến 12 khung giờ mỗi ngày.")
    with q.queue_lock():
        used = {item.get("publish_at") for item in _items() if occupies_slot(item)}
    rows = []
    for filename in videos:
        output_video(filename)
    cursor = day
    while len(rows) < len(videos):
        if (not skip_weekends or cursor.weekday() < 5):
            for slot in parsed_slots:
                if len(rows) == len(videos):
                    break
                dt = datetime.combine(cursor, slot, TZ)
                error = None
                try:
                    parse_time(dt.isoformat())
                except PostingError as exc:
                    error = str(exc)
                if dt.isoformat() in used:
                    error = "Khung giờ đã có video trong hàng đợi."
                rows.append({"video": videos[len(rows)], "publish_at": dt.isoformat(), "warning": error})
        cursor += timedelta(days=1)
        if cursor > day + timedelta(days=365):
            raise PostingError("invalid_rule", "Không tìm được đủ khung giờ trong một năm.")
    return rows


def schedule(videos: list[str], times: list[str]) -> dict:
    if not isinstance(videos, list) or not isinstance(times, list) or not videos or len(videos) != len(times) or len(videos) > 100:
        raise PostingError("invalid_request", "Danh sách video và giờ đăng phải có cùng số phần tử.")
    with q.queue_lock():
        items = _items()
        existing = {Path(item["video"]).name for item in items if item.get("status") != "skipped"}
        used = {item.get("publish_at") for item in items if occupies_slot(item)}
        errors, valid = [], []
        for i, (filename, when) in enumerate(zip(videos, times)):
            try:
                path = output_video(filename)
                dt = parse_time(when)
                if filename in existing:
                    raise PostingError("duplicate_video", "Video đã có trong hàng đợi.")
                if dt.isoformat() in used:
                    raise PostingError("duplicate_time", "Khung giờ đã có video.")
                if not path.with_suffix(".txt").is_file():
                    raise PostingError("missing_caption", "Video chưa có file caption .txt.")
                existing.add(filename)
                used.add(dt.isoformat())
                valid.append((path, dt))
            except PostingError as exc:
                errors.append({"index": i, "video": filename, "code": exc.code, "error": str(exc)})
        if errors:
            return {"created": [], "errors": errors}
        created = []
        for path, dt in valid:
            item = {"video": str(path), "caption_file": str(path.with_suffix(".txt")),
                    "publish_at": dt.isoformat(), "status": "pending", "attempts": 0,
                    "fb_video_id": None, "error": None}
            items.append(item)
            created.append(dict(item, idx=len(items)-1, video=path.name))
        if created:
            q.save_queue(items)
        return {"created": created, "errors": errors}


def change(idx: int, action: str, publish_at: str | None = None) -> dict:
    with q.queue_lock():
        items = _items()
        if idx < 0 or idx >= len(items):
            raise PostingError("not_found", "Không tìm thấy bài trong hàng đợi.")
        item = items[idx]
        state = item["status"]
        if action == "hide":
            if state == "submitting":
                raise PostingError("invalid_state", "Video đang gửi. Hãy đợi gửi xong trước khi xóa khỏi danh sách.")
            item["hidden"] = True
            if state in ("pending", "failed"):
                item["status"] = "skipped"
        elif action == "reschedule":
            if state not in ("pending", "failed"):
                raise PostingError("invalid_state", "Chỉ sửa giờ cho bài đang chờ hoặc bị lỗi.")
            dt = parse_time(publish_at)
            if any(i != idx and other.get("publish_at") == dt.isoformat() and occupies_slot(other)
                   for i, other in enumerate(items)):
                raise PostingError("duplicate_time", "Khung giờ đã có video.")
            item.update(publish_at=dt.isoformat(), status="pending", error=None)
        elif action == "retry":
            if state != "failed":
                raise PostingError("invalid_state", "Chỉ thử lại bài có lỗi xác định; cần kiểm tra bài chưa rõ kết quả trên Facebook.")
            parse_time(item["publish_at"])
            item.update(status="pending", error=None)
        elif action == "skip":
            if state not in ("pending", "failed"):
                raise PostingError("invalid_state", "Chỉ bỏ qua bài đang chờ hoặc bị lỗi.")
            item["status"] = "skipped"
        elif action == "restore":
            if state != "skipped":
                raise PostingError("invalid_state", "Chỉ khôi phục bài đã bỏ qua.")
            parse_time(item["publish_at"])
            if any(i != idx and other.get("publish_at") == item["publish_at"] and occupies_slot(other)
                   for i, other in enumerate(items)):
                raise PostingError("duplicate_time", "Khung giờ đã có video.")
            item["status"] = "pending"
        else:
            raise PostingError("invalid_action", "Thao tác không hợp lệ.")
        q.save_queue(items)
        return dict(item, idx=idx, video=Path(item["video"]).name)


def submit(dry_run: bool) -> list[dict]:
    now = datetime.now(TZ)
    with q.queue_lock():
        eligible = [(i, dict(item)) for i, item in enumerate(_items())
                    if item["status"] == "pending" and item.get("publish_at")
                    and now + MIN_LEAD <= datetime.fromisoformat(item["publish_at"]) <= now + HORIZON]
    if dry_run:
        return [{"idx": i, "video": Path(item["video"]).name,
                 "publish_at": item["publish_at"], "status": "dry_run"} for i, item in eligible]
    return [dict(submit_one(i), idx=i) for i, _ in eligible]


def _send_claimed(idx: int, item: dict, *, publish: bool = False) -> dict:
    """Network work happens outside the queue lock; submitting claims prevent duplicates."""
    started = clock_time.monotonic()
    try:
        path = output_video(Path(item["video"]).name)
        caption = path.with_suffix(".txt").read_text(encoding="utf-8").strip()
        affiliate = os.getenv("FB_AFFILIATE_LINE", "").strip()
        if affiliate and affiliate not in caption:
            caption = affiliate + "\n\n" + caption
        page_id, token = facebook_credentials()
        response = q.upload_video(path, caption, page_id=page_id,
                                  token=token, publish=publish,
                                  publish_at=None if publish else int(datetime.fromisoformat(item["publish_at"]).timestamp()))
        video_id = response.get("id") or response.get("video_id")
        if not video_id:
            raise RuntimeError("Facebook không trả ID video; cần kiểm tra trên Page.")
        update = dict(status="published" if publish else "scheduled", fb_video_id=video_id, error=None)
    except FacebookPermanentError as exc:
        update = dict(status="failed", error=str(exc)[:180])
    except FacebookUncertainError as exc:
        update = dict(status="needs_review", error=str(exc)[:240])
    except Exception as exc:
        update = dict(status="needs_review", error=type(exc).__name__)
    with q.queue_lock():
        items = _items()
        update.update(upload_elapsed_sec=round(clock_time.monotonic() - started, 1),
                      upload_finished_at=datetime.now(TZ).isoformat())
        items[idx].update(update)
        q.save_queue(items)
        return dict(items[idx], video=Path(items[idx]["video"]).name)


def publish_now(filename: str) -> dict:
    if not status()["configured"]:
        raise PostingError("not_configured", "Chưa cấu hình Facebook trong .env.")
    path = output_video(filename)
    if not path.with_suffix(".txt").is_file():
        raise PostingError("missing_caption", "Video chưa có file caption .txt.")
    with q.queue_lock():
        items = _items()
        if any(Path(item["video"]).name == filename for item in items):
            raise PostingError("duplicate_video", "Video đã có trong hàng đợi.")
        item = {"video": str(path), "caption_file": str(path.with_suffix(".txt")),
                "publish_at": datetime.now(TZ).isoformat(), "status": "submitting",
                "attempts": 1, "fb_video_id": None, "error": None,
                "upload_started_at": datetime.now(TZ).isoformat()}
        item["upload_pid"] = os.getpid()
        idx = len(items)
        items.append(item)
        q.save_queue(items)
    return dict(_send_claimed(idx, item, publish=True), idx=idx)


def submit_one(idx: int) -> dict:
    """Persist a claim before uploading, then release the lock for readers."""
    with q.queue_lock():
        items = _items()
        if idx < 0 or idx >= len(items):
            raise PostingError("not_found", "Không tìm thấy bài trong hàng đợi.")
        item = items[idx]
        if item["status"] != "pending":
            return dict(item, video=Path(item["video"]).name)
        if not status()["configured"]:
            raise PostingError("not_configured", "Chưa cấu hình Facebook trong .env.")
        parse_time(item["publish_at"])
        output_video(Path(item["video"]).name)
        item.update(status="submitting", attempts=item.get("attempts", 0) + 1, error=None)
        item["upload_started_at"] = datetime.now(TZ).isoformat()
        item["upload_pid"] = os.getpid()
        q.save_queue(items)
        claimed = dict(item)
    return _send_claimed(idx, claimed)
