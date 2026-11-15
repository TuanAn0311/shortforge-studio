"""Resumable idea -> script -> render -> Facebook schedule workflow."""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

from ai.client import FatalAIError
from core.checks import validate_script
from core.config import Settings, load_settings
from core.pipeline import (load_json, new_job, safe_child, save_json, step_analyze,
                           step_render_video, step_write_script, write_caption)
from core import posting

SHORTENERS = re.compile(r"https?://(?:bit\.ly|tinyurl\.com|t\.co|shorturl\.at|cutt\.ly|ow\.ly)/", re.I)
SLOTS = ((7, 30), (12, 30), (20, 0))


def _write(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def _event(job: Path, state: dict, stage: str, level: str, message: str, code: str = "") -> None:
    state.update(updated_at=datetime.now(posting.TZ).isoformat(), stage=stage, message=message)
    if level == "error":
        state["error"] = message
    _write(job / "state.json", state)
    with (job / "log.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"time": state["updated_at"], "stage": stage, "level": level,
                                 "message": message, "code": code}, ensure_ascii=False) + "\n")


def state_for(job: Path) -> dict:
    path = job / "state.json"
    if path.exists():
        return load_json(path)
    return {"idea": (job / "idea.txt").read_text(encoding="utf-8").strip(),
            "mode": "render", "script": "draft", "render": "pending", "publish": "not_queued",
            "stage": "draft", "progress": 0, "error": None, "message": "",
            "caption_hash": None, "post_idx": None}


def create(ideas: list[str], mode: str, settings: Settings | None = None,
           manual_script: dict | None = None) -> list[str]:
    if mode not in ("render", "render_and_schedule"):
        raise ValueError("Chế độ tự động không hợp lệ")
    if not ideas or len(ideas) > 100 or any(not isinstance(x, str) or not x.strip() for x in ideas):
        raise ValueError("Cần từ 1 đến 100 ý tưởng hợp lệ")
    if manual_script is not None and (not isinstance(manual_script, dict) or len(ideas) != 1):
        raise ValueError("Kịch bản JSON thủ công chỉ dùng với một ý tưởng.")
    s = settings or load_settings()
    if manual_script is not None:
        errors = validate_script(manual_script, s, strict_scene_count=False, strict_duration=False)
        if errors:
            raise ValueError("; ".join(errors))
    slugs = []
    for idea in ideas:
        job = new_job(idea.strip(), s)
        if manual_script is not None:
            _write(job / "script.json", manual_script)
        state = state_for(job)
        state["mode"] = mode
        _event(job, state, "draft", "info", "Đã tạo job tự động")
        slugs.append(job.name)
    return slugs


def list_auto(settings: Settings | None = None) -> list[dict]:
    s = settings or load_settings()
    result = []
    for path in sorted(s.jobs_path.glob("*/state.json"), reverse=True):
        job = path.parent
        try:
            state = load_json(path)
            result.append(dict(state, slug=job.name))
        except (OSError, ValueError):
            continue
    return result


def validate_caption(cfg: dict, caption: str, settings: Settings) -> None:
    if cfg.get("affiliate"):
        line = os.getenv("FB_AFFILIATE_LINE", "").strip()
        if not line or line not in caption:
            raise ValueError("Video affiliate cần dòng công bố FB_AFFILIATE_LINE trong caption.")
    if SHORTENERS.search(caption):
        raise ValueError("Caption chứa link rút gọn không được phép.")
    banned = [x.strip().casefold() for x in settings.auto_banned_keywords.split(",") if x.strip()]
    if any(word in caption.casefold() for word in banned):
        raise ValueError("Caption chứa từ khóa bị cấm trong Cài đặt.")


def next_slot(settings: Settings, now: datetime | None = None) -> str:
    now = now or datetime.now(posting.TZ)
    with posting.q.queue_lock():
        items = posting.q.load_queue()
    occupied = [datetime.fromisoformat(x["publish_at"]) for x in items
                if x.get("publish_at") and x.get("status") != "skipped"]
    for offset in range(30):
        day = (now + timedelta(days=offset)).date()
        daily = [dt for dt in occupied if dt.date() == day]
        if len(daily) >= settings.auto_max_posts_per_day:
            continue
        for hour, minute in SLOTS:
            slot = datetime.combine(day, datetime.min.time(), posting.TZ).replace(hour=hour, minute=minute)
            if slot < now + timedelta(minutes=15) or slot > now + timedelta(days=30):
                continue
            if all(abs((slot - x).total_seconds()) >= settings.auto_min_gap_hours * 3600 for x in occupied):
                return slot.isoformat()
    raise ValueError("Không còn khung giờ hợp lệ trong 30 ngày tới.")


def run_job(slug: str, settings: Settings | None = None, on_progress=None) -> dict:
    s = settings or load_settings()
    job = safe_child(s.jobs_path, slug)
    if not (job / "state.json").exists():
        raise ValueError("Job này không thuộc luồng Tự động.")
    state = state_for(job)
    idea = state["idea"]
    state["error"] = None
    last_pct = -1
    def progress(label, pct):
        nonlocal last_pct
        if pct == last_pct:
            return
        last_pct = pct
        state["progress"] = pct
        _event(job, state, state.get("stage", "script"), "info", label)
        if on_progress:
            on_progress(label, pct)
    try:
        cfg_path = job / "script.json"
        if state["script"] == "rejected":
            return state
        if state["script"] != "approved":
            if cfg_path.exists():
                cfg = load_json(cfg_path)
            else:
                for attempt in range(3):
                    try:
                        brief = step_analyze(idea, job, s, on_progress=progress)
                        cfg = step_write_script(brief, job, s, on_progress=progress)
                        break
                    except FatalAIError:
                        raise
                    except Exception:
                        if attempt == 2:
                            raise
                        time.sleep(2 ** attempt)
            state["script"] = "generated"
            _event(job, state, "script", "info", "Đã tạo kịch bản")
            errors = validate_script(cfg, s, strict_scene_count=False, strict_duration=False)
            if errors:
                state["script"] = "rejected"
                _event(job, state, "script", "error", "; ".join(errors), "invalid_script")
                return state
            state["script"] = "checked"
            _event(job, state, "script", "info", "Kịch bản hợp lệ")
            if cfg.get("needs_review"):
                state["script"] = "needs_review"
                _event(job, state, "script", "warning", "Kịch bản cần duyệt trước khi render")
                return state
            state["script"] = "approved"
            _event(job, state, "script", "info", "Kịch bản đã đạt cổng kiểm soát")
        else:
            cfg = load_json(cfg_path)
        if state["script"] != "approved" or cfg.get("needs_review"):
            return state
        errors = validate_script(cfg, s, strict_scene_count=False, strict_duration=False)
        if errors:
            raise ValueError("Kịch bản đã thay đổi và không hợp lệ: " + "; ".join(errors))
        script_hash = hashlib.sha256(json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        brief_path = job / "brief.json"
        brief = load_json(brief_path) if brief_path.exists() else {}
        caption_path = job / "caption.txt"
        if not caption_path.exists():
            write_caption(job, cfg, brief)
        if cfg.get("affiliate"):
            disclosure = os.getenv("FB_AFFILIATE_LINE", "").strip()
            if disclosure and disclosure not in caption_path.read_text(encoding="utf-8"):
                caption_path.write_text(disclosure + "\n\n" + caption_path.read_text(encoding="utf-8"), encoding="utf-8")
        caption_hash = hashlib.sha256(caption_path.read_bytes()).hexdigest()
        final = job / "final.mp4"
        if not (final.is_file() and state["render"] == "done" and state.get("caption_hash") == caption_hash
                and state.get("script_hash") == script_hash):
            state["render"] = "rendering"
            _event(job, state, "render", "info", "Đang dựng video")
            step_render_video(cfg, job, s, on_progress=progress)
            state.update(render="done", caption_hash=hashlib.sha256(caption_path.read_bytes()).hexdigest(),
                         script_hash=script_hash, progress=90)
            _event(job, state, "render", "info", "Đã render final.mp4")
        if state["mode"] != "render_and_schedule":
            _event(job, state, "publish", "info", "Đã render, chờ đăng thủ công")
            return state
        if not s.auto_publish_enabled:
            _event(job, state, "publish", "info", "Đăng tự động đang tắt; chờ đăng thủ công")
            return state
        if state["publish"] in ("scheduled", "skipped"):
            return state
        if not posting.status()["configured"]:
            state["publish"] = "failed"
            _event(job, state, "publish", "error", "Thiếu FB_PAGE_ID hoặc FB_PAGE_TOKEN trong .env", "missing_facebook")
            return state
        caption = caption_path.read_text(encoding="utf-8")
        validate_caption(cfg, caption, s)
        if state.get("post_idx") is None:
            when = next_slot(s)
            result = posting.schedule([job.name + ".mp4"], [when])
            if result["errors"]:
                raise ValueError(result["errors"][0]["error"])
            state.update(publish="queued", post_idx=result["created"][0]["idx"], progress=95)
            _event(job, state, "publish", "info", "Đã đưa video vào hàng đợi Facebook")
        else:
            existing = posting.list_posts()[state["post_idx"]]
            if existing["status"] == "needs_review" or existing["status"] == "submitting":
                raise ValueError("Cần kiểm tra bài trên Facebook trước khi tiếp tục.")
            if existing["status"] == "scheduled":
                state["publish"] = "scheduled"
                _event(job, state, "publish", "info", "Facebook đã nhận lịch")
                return state
            if existing["status"] == "failed":
                posting.change(state["post_idx"], "retry")
        result = posting.submit_one(state["post_idx"])
        state.update(publish="scheduled" if result["status"] == "scheduled" else "failed", progress=100)
        _event(job, state, "publish", "info" if state["publish"] == "scheduled" else "error",
               "Facebook đã nhận lịch" if state["publish"] == "scheduled" else "Cần kiểm tra bài trên Facebook",
               "" if state["publish"] == "scheduled" else "facebook_uncertain")
        return state
    except FatalAIError as exc:
        _event(job, state, "script", "error", "Lỗi xác thực AI; kiểm tra API key.", "fatal_ai")
        raise
    except Exception as exc:
        stage = state.get("stage", "script")
        if stage == "render":
            state["render"] = "failed"
        elif stage == "publish":
            state["publish"] = "failed"
        _event(job, state, stage, "error", str(exc), type(exc).__name__)
        return state


def approve(slug: str, settings: Settings | None = None) -> dict:
    s = settings or load_settings()
    job = safe_child(s.jobs_path, slug)
    state = state_for(job)
    if state["script"] != "needs_review":
        raise ValueError("Job không ở trạng thái chờ duyệt.")
    cfg = load_json(job / "script.json")
    errors = validate_script(cfg, s, strict_scene_count=False, strict_duration=False)
    if errors:
        raise ValueError("; ".join(errors))
    cfg["needs_review"] = False
    _write(job / "script.json", cfg)
    state["script"] = "approved"
    _event(job, state, "script", "info", "Đã duyệt kịch bản")
    return state


def reject(slug: str, settings: Settings | None = None) -> dict:
    s = settings or load_settings()
    job = safe_child(s.jobs_path, slug)
    state = state_for(job)
    if state["script"] != "needs_review":
        raise ValueError("Job không ở trạng thái chờ duyệt.")
    state["script"] = "rejected"
    _event(job, state, "script", "warning", "Đã từ chối kịch bản")
    return state


def dry_plan(ideas: list[str], mode: str, settings: Settings | None = None) -> dict:
    s = settings or load_settings()
    return {"ideas": ideas, "mode": mode, "count": len(ideas),
            "auto_publish_enabled": s.auto_publish_enabled, "max_posts_per_day": s.auto_max_posts_per_day,
            "facebook_configured": posting.status()["configured"]}
