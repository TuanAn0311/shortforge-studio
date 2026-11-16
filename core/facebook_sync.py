"""Read remote Page schedules and reconcile known local video IDs."""
from __future__ import annotations

from datetime import datetime
import os

import requests

from core import posting
from scripts.facebook_upload import GRAPH_VERSION, facebook_credentials


def _get(path: str, params: dict) -> dict:
    _, token = facebook_credentials()
    try:
        response = requests.get(f"https://graph.facebook.com/{GRAPH_VERSION}/{path}", params=params,
                                headers={"Authorization": "Bearer " + token}, timeout=(10, 30))
        data = response.json()
    except (requests.RequestException, ValueError):
        raise posting.PostingError("sync_network", "Không đọc được lịch Facebook. Kiểm tra mạng và thử đồng bộ lại.") from None
    if not response.ok or not isinstance(data, dict) or data.get("error"):
        error = data.get("error", {}) if isinstance(data, dict) else {}
        code = error.get("code") if isinstance(error, dict) else None
        subcode = error.get("error_subcode") if isinstance(error, dict) else None
        if code == 190:
            if subcode == 463:
                raise posting.PostingError("facebook_token_expired", "Token Facebook đã hết hạn (190/463). Lấy Page Access Token mới và thay FB_PAGE_TOKEN trong .env. Studio đọc lại token ở lần gọi tiếp theo.")
            raise posting.PostingError("facebook_token_invalid", "Token Facebook không còn hợp lệ (190). Lấy lại Page Access Token và cập nhật FB_PAGE_TOKEN trong .env.")
        if code in (10, 200):
            raise posting.PostingError("sync_permission", "Token không có quyền đọc lịch Page. Kiểm tra pages_read_engagement/pages_manage_posts và quyền quản lý đúng Page.")
        if code == 100:
            raise posting.PostingError("sync_request", "Facebook không hỗ trợ truy vấn lịch này cho Page hoặc trường dữ liệu yêu cầu (100). Cần kiểm tra endpoint; không phải kết luận token hết hạn.")
        raise posting.PostingError("sync_permission", "Facebook từ chối đọc lịch. Kiểm tra hạn token và quyền pages_read_engagement/pages_manage_posts.")
    return data


def _video_ids(post: dict) -> set[str]:
    result = {str(post.get("object_id") or "")}
    for attachment in (post.get("attachments") or {}).get("data", []):
        result.add(str((attachment.get("target") or {}).get("id") or ""))
        for child in (attachment.get("subattachments") or {}).get("data", []):
            result.add(str((child.get("target") or {}).get("id") or ""))
    result.discard("")
    return result


def sync() -> dict:
    if not posting.status()["configured"]:
        raise posting.PostingError("not_configured", "Chưa cấu hình Facebook trong .env.")
    snapshot = posting.list_posts()
    candidates = {str(row["fb_video_id"]): row for row in snapshot
                  if row.get("fb_video_id") and row["status"] in ("scheduled", "remote_missing")}
    if not candidates:
        return {"updated": 0, "removed": 0, "restored": 0, "remote_total": 0, "checked": 0, "warnings": []}
    remote = {}
    remote_posts = set()
    params = {"fields": "id,scheduled_publish_time,attachments{target,subattachments{target}}", "limit": 100}
    for _ in range(100):
        page_id, _ = facebook_credentials()
        page = _get(page_id + "/scheduled_posts", params)
        if not isinstance(page.get("data"), list):
            raise posting.PostingError("sync_incomplete", "Facebook trả danh sách không đầy đủ. Giữ nguyên hàng đợi.")
        for post in page["data"]:
            remote_posts.add(str(post.get("id")))
            for video_id in _video_ids(post):
                if video_id in candidates:
                    remote[video_id] = post
            for video_id, row in candidates.items():
                if row.get("fb_post_id") == str(post.get("id")):
                    remote[video_id] = post
        after = (page.get("paging", {}).get("cursors") or {}).get("after")
        if not page.get("paging", {}).get("next"):
            break
        if not after or params.get("after") == after:
            raise posting.PostingError("sync_paging", "Không đọc hết lịch Facebook; hãy thử đồng bộ lại.")
        params["after"] = after
    else:
        raise posting.PostingError("sync_incomplete", "Chưa đọc hết các trang lịch Facebook. Giữ nguyên hàng đợi.")
    warnings, updates = [], {}
    for video_id, row in candidates.items():
        post = remote.get(video_id)
        if post is None:
            updates[video_id] = {"status": "remote_missing",
                                 "facebook_synced_at": datetime.now(posting.TZ).isoformat(),
                                 "sync_error": "Không còn trong danh sách lịch Facebook; đã giải phóng khung giờ. Bài có thể đã đăng, bị gỡ lịch hoặc không còn được API liệt kê."}
            continue
        try:
            timestamp = float(post.get("scheduled_publish_time") or 0)
            if timestamp <= 0:
                raise ValueError()
            when = datetime.fromtimestamp(timestamp, posting.TZ).isoformat()
        except (ValueError, TypeError, OverflowError, OSError):
            warnings.append(f"Bài #{row['idx']+1}: Facebook chưa trả giờ đăng hợp lệ. Giữ lịch cũ.")
            continue
        updates[video_id] = {"status": "scheduled", "publish_at": when, "fb_post_id": str(post["id"]),
                             "facebook_synced_at": datetime.now(posting.TZ).isoformat(), "sync_error": None}
    changed = removed = restored = 0
    with posting.q.queue_lock():
        items = posting.q.load_queue()
        for item in items:
            vid = str(item.get("fb_video_id") or "")
            if item["status"] not in ("scheduled", "remote_missing") or vid not in updates:
                continue
            if updates[vid].get("status") == "remote_missing":
                removed += item["status"] != "remote_missing"
            else:
                restored += item["status"] == "remote_missing"
                changed += item.get("publish_at") != updates[vid]["publish_at"]
            item.update(updates[vid])
        if updates:
            posting.q.save_queue(items)
    return {"updated": changed, "removed": removed, "restored": restored,
            "remote_total": len(remote_posts), "checked": len(candidates), "warnings": warnings}
