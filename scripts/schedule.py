"""Build and submit a local Facebook Page video schedule.

The queue is persistent. An uncertain upload is never retried automatically.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import time as clock_time
from contextlib import contextmanager
from datetime import datetime, time, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
from zoneinfo import ZoneInfo

try:
    from scripts.facebook_upload import ROOT, upload_video
except ModuleNotFoundError:
    from facebook_upload import ROOT, upload_video


TZ = ZoneInfo("Asia/Ho_Chi_Minh")
OUT_DIR = ROOT / "output"
QUEUE = ROOT / "queue" / "posts.json"
LOCK = ROOT / "queue" / "posts.lock"
POST_TIMES = ((7, 30), (12, 30), (20, 0))
MIN_LEAD = timedelta(minutes=15)
SUBMIT_HORIZON = timedelta(days=30)


class QueueBusyError(ValueError):
    pass


@contextmanager
def queue_lock():
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    deadline = clock_time.monotonic() + 5
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            if clock_time.monotonic() >= deadline:
                raise QueueBusyError("Hàng đợi đang được xử lý. Vui lòng đợi vài giây rồi thử lại.") from None
            clock_time.sleep(0.025)
    try:
        os.close(fd)
        yield
    finally:
        LOCK.unlink(missing_ok=True)


def save_queue(items: list[dict]) -> None:
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="posts-", suffix=".json.tmp", dir=QUEUE.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(items, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        for attempt in range(5):
            try:
                os.replace(temporary, QUEUE)
                return
            except PermissionError:
                if attempt < 4:
                    clock_time.sleep(0.15 * (attempt + 1))
        # On Windows a reader can prevent replacing an open destination.
        # Keep a recoverable copy before updating that destination in place.
        backup = QUEUE.with_suffix(".json.bak")
        if QUEUE.exists():
            shutil.copyfile(QUEUE, backup)
        with QUEUE.open("r+b" if QUEUE.exists() else "wb") as target:
            target.seek(0)
            target.write(temporary.read_bytes())
            target.truncate()
            target.flush()
            os.fsync(target.fileno())
    finally:
        temporary.unlink(missing_ok=True)


def load_queue() -> list[dict]:
    if not QUEUE.exists():
        return []
    try:
        items = json.loads(QUEUE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        backup = QUEUE.with_suffix(".json.bak")
        if not backup.exists():
            raise
        items = json.loads(backup.read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise ValueError("queue/posts.json phải là mảng JSON")
    return items


def next_slots(used: set[str], count: int, now: datetime):
    day = now.date()
    yielded = 0
    while yielded < count:
        for hour, minute in POST_TIMES:
            slot = datetime.combine(day, time(hour, minute), TZ)
            label = slot.isoformat()
            if slot >= now + MIN_LEAD and label not in used:
                used.add(label)
                yielded += 1
                yield label
                if yielded == count:
                    return
        day += timedelta(days=1)


def build(items: list[dict]) -> int:
    known = {str(Path(item["video"]).resolve()) for item in items}
    added = 0
    for video in sorted(OUT_DIR.glob("*.mp4")):
        caption = video.with_suffix(".txt")
        if not caption.is_file() or video.stat().st_size == 0:
            continue
        path = str(video.resolve())
        if path in known:
            continue
        items.append({"video": path, "caption_file": str(caption.resolve()),
                      "publish_at": None, "status": "pending", "attempts": 0,
                      "fb_video_id": None, "error": None})
        known.add(path)
        added += 1
    now = datetime.now(TZ)
    used = {item["publish_at"] for item in items if item.get("publish_at") and item.get("status") not in ("skipped", "remote_missing", "published")}
    unslotted = [item for item in items if item["status"] == "pending" and
                 (not item.get("publish_at") or datetime.fromisoformat(item["publish_at"]) < now + MIN_LEAD)]
    for item in unslotted:
        if item.get("publish_at"):
            used.discard(item["publish_at"])
    for item, slot in zip(unslotted, next_slots(used, len(unslotted), now)):
        item["publish_at"] = slot
    save_queue(items)
    return added


def submit(items: list[dict], dry_run: bool) -> list[dict]:
    from core import posting
    results = posting.submit(dry_run)
    for result in results:
        print(f"{result['status']}: {Path(result['video']).name}")
    return load_queue()


def show_status(items: list[dict]) -> None:
    print(f"{'Trạng thái':<16} {'Giờ đăng':<27} Video")
    for item in items:
        print(f"{item['status']:<16} {str(item.get('publish_at') or ''):<27} {Path(item['video']).name}")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Hàng đợi đăng video Facebook Page")
    parser.add_argument("cmd", choices=("build", "submit", "status"))
    parser.add_argument("--dry-run", action="store_true", help="Xem trước, không upload")
    args = parser.parse_args()
    try:
        if args.cmd == "submit":
            items = submit([], args.dry_run)
        else:
            with queue_lock():
                items = load_queue()
                if args.cmd == "build":
                    added = build(items)
                    print(f"Đã thêm {added} video.")
        show_status(items)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
