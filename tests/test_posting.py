from datetime import datetime, timedelta
from pathlib import Path

import pytest

from core import posting


@pytest.fixture
def isolated_queue(tmp_path, monkeypatch):
    out = tmp_path / "output"
    out.mkdir()
    queue = tmp_path / "queue"
    monkeypatch.setattr(posting.q, "OUT_DIR", out)
    monkeypatch.setattr(posting.q, "QUEUE", queue / "posts.json")
    monkeypatch.setattr(posting.q, "LOCK", queue / "posts.lock")
    for name in ("a", "b", "c"):
        (out / f"{name}.mp4").write_bytes(b"video")
        (out / f"{name}.txt").write_text("Caption", encoding="utf-8")
    return out


def future(days=2):
    return (datetime.now(posting.TZ) + timedelta(days=days)).replace(hour=20, minute=0, second=0, microsecond=0).isoformat()


def test_time_validation_and_duplicate(isolated_queue):
    with pytest.raises(posting.PostingError, match="15 phút"):
        posting.parse_time((datetime.now(posting.TZ) + timedelta(minutes=5)).isoformat())
    with pytest.raises(posting.PostingError, match="30 ngày"):
        posting.parse_time(future(31))
    first = posting.schedule(["a.mp4"], [future()])
    assert len(first["created"]) == 1
    second = posting.schedule(["b.mp4"], [future()])
    assert second["errors"][0]["code"] == "duplicate_time"


def test_preview_slots_and_weekends(isolated_queue):
    day = datetime.now(posting.TZ).date() + timedelta(days=2)
    while day.weekday() != 4:
        day += timedelta(days=1)
    rows = posting.preview(["a.mp4", "b.mp4", "c.mp4"], day.isoformat(), ["07:30", "20:00"], True)
    assert [datetime.fromisoformat(r["publish_at"]).weekday() for r in rows] == [4, 4, 0]
    assert rows[0]["publish_at"] < rows[1]["publish_at"] < rows[2]["publish_at"]


def test_dry_run_and_scheduled_never_upload(isolated_queue, monkeypatch):
    posting.schedule(["a.mp4"], [future()])
    def forbidden(*args, **kwargs):
        raise AssertionError("network called")
    monkeypatch.setattr(posting.q, "upload_video", forbidden)
    assert posting.submit(True)[0]["status"] == "dry_run"
    with posting.q.queue_lock():
        items = posting.q.load_queue()
        items[0]["status"] = "scheduled"
        posting.q.save_queue(items)
    assert posting.submit(False) == []


def test_reschedule_scheduled_rejected_and_outside_output(isolated_queue, tmp_path):
    posting.schedule(["a.mp4"], [future()])
    with posting.q.queue_lock():
        items = posting.q.load_queue()
        items[0]["status"] = "scheduled"
        posting.q.save_queue(items)
    with pytest.raises(posting.PostingError, match="Chỉ sửa giờ"):
        posting.change(0, "reschedule", future(3))
    outside = tmp_path / "elsewhere.mp4"
    outside.write_bytes(b"video")
    with pytest.raises(posting.PostingError):
        posting.output_video(str(outside))
    with pytest.raises(posting.PostingError):
        posting.output_video("../elsewhere.mp4")


def test_submit_one_schedules_only_selected_video(isolated_queue, monkeypatch):
    first = future()
    second = future(3)
    posting.schedule(["a.mp4", "b.mp4"], [first, second])
    monkeypatch.setenv("FB_PAGE_ID", "123")
    monkeypatch.setenv("FB_PAGE_TOKEN", "test-token")
    uploaded = []
    def fake_upload(path, caption, **kwargs):
        uploaded.append(path.name)
        assert kwargs["publish_at"] == int(datetime.fromisoformat(first).timestamp())
        return {"id": "video-42"}
    monkeypatch.setattr(posting.q, "upload_video", fake_upload)
    result = posting.submit_one(0)
    assert result["status"] == "scheduled"
    assert result["fb_video_id"] == "video-42"
    assert uploaded == ["a.mp4"]
    assert posting.list_posts()[1]["status"] == "pending"


def test_queue_write_falls_back_when_windows_replace_denied(isolated_queue, monkeypatch):
    posting.schedule(["a.mp4"], [future()])
    original = posting.q.QUEUE.read_text(encoding="utf-8")
    def denied(source, target):
        raise PermissionError(5, "Access is denied", str(target))
    monkeypatch.setattr(posting.q.os, "replace", denied)
    changed = posting.change(0, "skip")
    assert changed["status"] == "skipped"
    assert posting.q.load_queue()[0]["status"] == "skipped"
    assert posting.q.QUEUE.with_suffix(".json.bak").read_text(encoding="utf-8") == original


def test_parallel_read_waits_for_queue_lock(isolated_queue):
    from concurrent.futures import ThreadPoolExecutor
    import threading
    posting.schedule(["a.mp4"], [future()])
    started = threading.Event()
    def read():
        started.set()
        return posting.list_posts()
    with ThreadPoolExecutor(max_workers=2) as pool:
        with posting.q.queue_lock():
            task = pool.submit(read)
            assert started.wait(1)
            assert not task.done()
        assert task.result(timeout=2)[0]["video"] == "a.mp4"


def test_windows_disconnect_filter_is_narrow():
    from types import SimpleNamespace
    from web.asyncio_compat import is_shutdown_reset
    def callback():
        pass
    callback.__module__ = "asyncio.proactor_events"
    callback.__name__ = "_call_connection_lost"
    exc = ConnectionResetError()
    exc.winerror = 10054
    ctx = {"exception": exc, "handle": SimpleNamespace(_callback=callback)}
    assert is_shutdown_reset(ctx)
    callback.__name__ = "upload_video"
    assert not is_shutdown_reset(ctx)
    callback.__name__ = "_call_connection_lost"
    ctx["exception"] = RuntimeError("real failure")
    assert not is_shutdown_reset(ctx)


def test_upload_releases_queue_lock_and_claim_blocks_duplicate(isolated_queue, monkeypatch):
    posting.schedule(["a.mp4"], [future()])
    monkeypatch.setenv("FB_PAGE_ID", "123")
    monkeypatch.setenv("FB_PAGE_TOKEN", "test-token")
    calls = []
    def upload(*args, **kwargs):
        calls.append(1)
        assert posting.list_posts()[0]["status"] == "submitting"
        assert posting.submit_one(0)["status"] == "submitting"
        return {"id": "42"}
    monkeypatch.setattr(posting.q, "upload_video", upload)
    assert posting.submit_one(0)["status"] == "scheduled"
    assert len(calls) == 1


def test_duration_cache_invalidates_on_file_change(isolated_queue, monkeypatch):
    from types import SimpleNamespace
    calls = []
    def probe(*args, **kwargs):
        calls.append(1)
        return SimpleNamespace(returncode=0, stdout="12.5")
    posting._duration.cache_clear()
    monkeypatch.setattr(posting.subprocess, "run", probe)
    first = posting.sources()
    assert len(calls) == 3
    assert posting.sources() == first
    assert len(calls) == 3
    (isolated_queue / "a.mp4").write_bytes(b"updated-video")
    posting.sources()
    assert len(calls) == 4


def test_uncertain_upload_keeps_reason_and_timing(isolated_queue, monkeypatch):
    posting.schedule(["a.mp4"], [future()])
    monkeypatch.setenv("FB_PAGE_ID", "123")
    monkeypatch.setenv("FB_PAGE_TOKEN", "test-token")
    def upload(*args, **kwargs):
        raise posting.FacebookUncertainError("Facebook chưa rõ kết quả: ReadTimeout")
    monkeypatch.setattr(posting.q, "upload_video", upload)
    result = posting.submit_one(0)
    assert result["status"] == "needs_review"
    assert "ReadTimeout" in result["error"]
    assert result["upload_started_at"]
    assert result["upload_finished_at"]
    assert result["upload_elapsed_sec"] >= 0


def test_hide_queue_preserves_history_and_skips_pending(isolated_queue):
    posting.schedule(["a.mp4", "b.mp4"], [future(), future(3)])
    with posting.q.queue_lock():
        items = posting.q.load_queue()
        items[1].update(status="scheduled", fb_video_id="42")
        posting.q.save_queue(items)
    assert posting.change(0, "hide")["status"] == "skipped"
    assert posting.change(1, "hide")["fb_video_id"] == "42"
    rows = posting.list_posts()
    assert len(rows) == 2
    assert all(row["hidden"] for row in rows)
    assert posting.occupies_slot(rows[1])
