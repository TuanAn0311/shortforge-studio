from datetime import datetime, timedelta
from pathlib import Path

import pytest

from ai.client import FatalAIError
from core import automation, posting
from core.config import Settings
from scripts.facebook_upload import FacebookPermanentError, FacebookUncertainError, upload_video


@pytest.fixture
def env(tmp_path, monkeypatch):
    jobs, out, queue = (tmp_path / n for n in ("jobs", "output", "queue"))
    jobs.mkdir(); out.mkdir(); queue.mkdir()
    cover = tmp_path / "cover.jpg"
    cover.write_bytes(b"test-cover")
    monkeypatch.setattr("scripts.facebook_upload.upload_thumbnail", lambda video: cover)
    monkeypatch.setattr(posting.q, "OUT_DIR", out)
    monkeypatch.setattr(posting.q, "QUEUE", queue / "posts.json")
    monkeypatch.setattr(posting.q, "LOCK", queue / "posts.lock")
    s = Settings(jobs_dir=str(jobs), output_dir=str(out))
    slug = automation.create(["Ý tưởng thử"], "render_and_schedule", s)[0]
    job = jobs / slug
    return s, job, out


def script(job, **extra):
    cfg = {"scenes": [{"voice_text": "Xin chào"}], "caption": "Nội dung"}
    cfg.update(extra)
    automation._write(job / "script.json", cfg)
    return cfg


def fake_caption(job, cfg, brief):
    (job / "caption.txt").write_text(cfg["caption"], encoding="utf-8")


def test_needs_review_blocks_render(env, monkeypatch):
    s, job, _ = env
    script(job, needs_review=True)
    monkeypatch.setattr(automation, "validate_script", lambda *a, **k: [])
    monkeypatch.setattr(automation, "step_render_video", lambda *a, **k: pytest.fail("render called"))
    state = automation.run_job(job.name, s)
    assert state["script"] == "needs_review"
    assert state["render"] == "pending"


def test_manual_script_skips_ai(tmp_path, monkeypatch):
    s = Settings(jobs_dir=str(tmp_path / "jobs"), output_dir=str(tmp_path / "output"))
    monkeypatch.setattr(automation, "validate_script", lambda *a, **k: [])
    slug = automation.create(["Nhập tay"], "render", s, {"scenes": [{"voice_text": "Xin chào"}], "caption": "Nội dung"})[0]
    monkeypatch.setattr(automation, "step_analyze", lambda *a, **k: pytest.fail("AI called"))
    monkeypatch.setattr(automation, "validate_script", lambda *a, **k: [])
    monkeypatch.setattr(automation, "write_caption", fake_caption)
    def render(cfg, job, settings, **kwargs):
        (job / "final.mp4").write_bytes(b"video")
    monkeypatch.setattr(automation, "step_render_video", render)
    assert automation.run_job(slug, s)["render"] == "done"


def test_disabled_publish_and_idempotent_render(env, monkeypatch):
    s, job, _ = env
    script(job)
    monkeypatch.setattr(automation, "validate_script", lambda *a, **k: [])
    monkeypatch.setattr(automation, "write_caption", fake_caption)
    calls = []
    def render(cfg, job_path, settings, **kwargs):
        calls.append(1)
        (job_path / "final.mp4").write_bytes(b"video")
    monkeypatch.setattr(automation, "step_render_video", render)
    monkeypatch.setattr(automation.posting, "schedule", lambda *a: pytest.fail("Facebook queue called"))
    first = automation.run_job(job.name, s)
    second = automation.run_job(job.name, s)
    assert first["render"] == second["render"] == "done"
    assert second["publish"] == "not_queued"
    assert len(calls) == 1


def test_daily_limit_moves_to_next_day(env):
    s, _, out = env
    s.auto_max_posts_per_day = 1
    now = datetime.now(posting.TZ) + timedelta(days=2)
    now = now.replace(hour=6, minute=0, second=0, microsecond=0)
    first = now.replace(hour=7, minute=30)
    with posting.q.queue_lock():
        posting.q.save_queue([{"video": str(out / "old.mp4"), "publish_at": first.isoformat(), "status": "scheduled"}])
    chosen = datetime.fromisoformat(automation.next_slot(s, now))
    assert chosen.date() == first.date() + timedelta(days=1)


def test_affiliate_gate_and_outside_output(env, monkeypatch):
    s, job, _ = env
    monkeypatch.delenv("FB_AFFILIATE_LINE", raising=False)
    with pytest.raises(ValueError, match="affiliate"):
        automation.validate_caption({"affiliate": True}, "Nội dung", s)
    with pytest.raises(posting.PostingError):
        posting.output_video(str(job / "final.mp4"))


def test_fatal_ai_stops_without_retry(env, monkeypatch):
    s, job, _ = env
    calls = []
    def fatal(*args, **kwargs):
        calls.append(1)
        raise FatalAIError("key invalid")
    monkeypatch.setattr(automation, "step_analyze", fatal)
    with pytest.raises(FatalAIError):
        automation.run_job(job.name, s)
    assert len(calls) == 1
    assert automation.state_for(job)["script"] == "draft"


def test_dry_plan_no_side_effects(env, monkeypatch):
    s, _, _ = env
    monkeypatch.setattr(automation, "step_analyze", lambda *a, **k: pytest.fail("AI called"))
    assert automation.dry_plan(["A"], "render", s)["count"] == 1


def test_facebook_permanent_and_uncertain(env, monkeypatch):
    _, _, out = env
    video = out / "sample.mp4"
    video.write_bytes(b"video")
    class Response:
        def __init__(self, code): self.status_code = code; self.ok = False
        def json(self): return {"error": {"code": 190 if self.status_code == 401 else 1, "message": "API error"}}
    import scripts.facebook_upload as fb
    monkeypatch.setattr(fb.requests, "post", lambda *a, **k: Response(401))
    with pytest.raises(FacebookPermanentError):
        upload_video(video, "caption", page_id="123", token="token")
    monkeypatch.setattr(fb.requests, "post", lambda *a, **k: Response(503))
    with pytest.raises(FacebookUncertainError):
        upload_video(video, "caption", page_id="123", token="token")


def test_facebook_connect_timeout_retries_before_upload(env, monkeypatch):
    _, _, out = env
    video = out / "sample.mp4"
    video.write_bytes(b"video")
    import scripts.facebook_upload as fb
    calls = []
    class Accepted:
        ok = True
        status_code = 200
        def json(self): return {"id": "42"}
    def post(*args, **kwargs):
        calls.append(1)
        if len(calls) < 3:
            raise fb.requests.ConnectTimeout()
        return Accepted()
    monkeypatch.setattr(fb.requests, "post", post)
    monkeypatch.setattr(fb.time, "sleep", lambda seconds: None)
    assert upload_video(video, "caption", page_id="123", token="token")["id"] == "42"
    assert len(calls) == 3
