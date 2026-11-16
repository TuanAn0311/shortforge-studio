from datetime import datetime, timedelta

import pytest

from core import facebook_sync, posting


@pytest.fixture
def queue(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_PAGE_ID", "123")
    monkeypatch.setenv("FB_PAGE_TOKEN", "test-token")
    monkeypatch.setattr(posting.q, "QUEUE", tmp_path / "posts.json")
    monkeypatch.setattr(posting.q, "LOCK", tmp_path / "posts.lock")
    old = (datetime.now(posting.TZ) + timedelta(days=2)).replace(second=0, microsecond=0)
    posting.q.save_queue([{"video": "example.mp4", "status": "scheduled", "publish_at": old.isoformat(),
                           "fb_video_id": "987", "attempts": 1}])
    return old


def test_sync_updates_remote_schedule_and_releases_old_slot(queue, monkeypatch):
    new = queue + timedelta(hours=3)
    monkeypatch.setattr(facebook_sync, "_get", lambda *args: {"data": [
        {"id": "123_post", "scheduled_publish_time": int(new.timestamp()),
         "attachments": {"data": [{"target": {"id": "987"}}]}}]})
    result = facebook_sync.sync()
    assert result["updated"] == 1
    assert result["warnings"] == []
    row = posting.list_posts()[0]
    assert row["publish_at"] == new.isoformat()
    assert row["status"] == "scheduled"
    assert row["fb_post_id"] == "123_post"
    assert row["publish_at"] != queue.isoformat()


def test_missing_remote_post_archives_and_releases_slot(queue, monkeypatch):
    monkeypatch.setattr(facebook_sync, "_get", lambda *args: {"data": []})
    result = facebook_sync.sync()
    assert result["removed"] == 1
    assert result["updated"] == 0
    assert posting.list_posts()[0]["publish_at"] == queue.isoformat()
    assert posting.list_posts()[0]["status"] == "remote_missing"
    assert not posting.occupies_slot(posting.list_posts()[0])
    assert posting.list_posts()[0]["fb_video_id"] == "987"


def test_permission_failure_does_not_modify_queue(queue, monkeypatch):
    def denied(*args):
        raise posting.PostingError("sync_permission", "Token thiếu quyền")
    monkeypatch.setattr(facebook_sync, "_get", denied)
    with pytest.raises(posting.PostingError):
        facebook_sync.sync()
    assert posting.list_posts()[0]["publish_at"] == queue.isoformat()


def test_sync_follows_cursor(queue, monkeypatch):
    pages = []
    def get(path, params):
        pages.append(dict(params))
        if len(pages) == 1:
            return {"data": [], "paging": {"next": "not-followed", "cursors": {"after": "cursor-1"}}}
        return {"data": [{"id": "post-1", "scheduled_publish_time": int(queue.timestamp()),
                          "attachments": {"data": [{"target": {"id": "987"}}]}}]}
    monkeypatch.setattr(facebook_sync, "_get", get)
    facebook_sync.sync()
    assert pages[1]["after"] == "cursor-1"


def test_expired_token_reports_specific_action(queue, monkeypatch):
    class Expired:
        ok = False
        def json(self):
            return {"error": {"code": 190, "error_subcode": 463, "message": "expired"}}
    monkeypatch.setattr(facebook_sync.requests, "get", lambda *a, **k: Expired())
    with pytest.raises(posting.PostingError) as caught:
        facebook_sync.sync()
    assert caught.value.code == "facebook_token_expired"
    assert "FB_PAGE_TOKEN" in str(caught.value)
    assert posting.list_posts()[0]["publish_at"] == queue.isoformat()
    assert posting.list_posts()[0]["status"] == "scheduled"


def test_incomplete_remote_response_never_archives(queue, monkeypatch):
    monkeypatch.setattr(facebook_sync, "_get", lambda *args: {})
    with pytest.raises(posting.PostingError):
        facebook_sync.sync()
    assert posting.list_posts()[0]["status"] == "scheduled"


def test_archived_video_reappears_in_facebook_schedule(queue, monkeypatch):
    with posting.q.queue_lock():
        items = posting.q.load_queue()
        items[0]["status"] = "remote_missing"
        posting.q.save_queue(items)
    new = queue + timedelta(hours=2)
    monkeypatch.setattr(facebook_sync, "_get", lambda *args: {"data": [
        {"id": "123_post", "scheduled_publish_time": int(new.timestamp()),
         "attachments": {"data": [{"target": {"id": "987"}}]}}]})
    result = facebook_sync.sync()
    assert result["restored"] == 1
    assert result["remote_total"] == 1
    assert posting.list_posts()[0]["status"] == "scheduled"
    assert posting.list_posts()[0]["publish_at"] == new.isoformat()
