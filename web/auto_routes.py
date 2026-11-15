"""API routes for the resumable automation workflow."""
from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path

from starlette.responses import JSONResponse
from starlette.routing import Route

from core import automation, posting
from core.config import load_settings, save_settings
from core.pipeline import load_json, safe_child


def _error(exc: Exception, code: int = 400):
    return JSONResponse({"error": str(exc)}, status_code=code)


async def run(request):
    from web.server import runner
    try:
        body = await request.json()
        ideas = body.get("ideas")
        if not isinstance(ideas, list):
            raise ValueError("ideas phải là danh sách.")
        mode = body.get("mode", "render")
        slugs = await asyncio.to_thread(automation.create, ideas, mode, None, body.get("script"))
        runner.start_auto_batch(slugs)
        return JSONResponse({"job_ids": slugs})
    except (ValueError, RuntimeError, TypeError) as exc:
        return _error(exc)


async def jobs(request):
    return JSONResponse({"jobs": await asyncio.to_thread(automation.list_auto)})


async def status(request):
    s = load_settings()
    posts = await asyncio.to_thread(posting.list_posts)
    today = datetime.now(posting.TZ).date()
    scheduled = [p for p in posts if p["status"] in ("pending", "scheduled") and p.get("publish_at")]
    count = sum(datetime.fromisoformat(p["publish_at"]).date() == today for p in scheduled)
    future = sorted((p["publish_at"] for p in scheduled if datetime.fromisoformat(p["publish_at"]) > datetime.now(posting.TZ)))
    return JSONResponse({"auto_publish_enabled": s.auto_publish_enabled,
                         "facebook_configured": posting.status()["configured"],
                         "today_scheduled": count, "max_posts_per_day": s.auto_max_posts_per_day,
                         "min_gap_hours": s.auto_min_gap_hours,
                         "auto_banned_keywords": s.auto_banned_keywords,
                         "next_publish_at": future[0] if future else None})


async def settings(request):
    try:
        body = await request.json()
        allowed = {key: body[key] for key in
                   ("auto_publish_enabled", "auto_max_posts_per_day", "auto_min_gap_hours", "auto_banned_keywords")
                   if key in body}
        updated = await asyncio.to_thread(save_settings, allowed)
        return JSONResponse({"auto_publish_enabled": updated.auto_publish_enabled,
                             "max_posts_per_day": updated.auto_max_posts_per_day,
                             "min_gap_hours": updated.auto_min_gap_hours})
    except (ValueError, TypeError) as exc:
        return _error(exc)


async def action(request):
    from web.server import runner
    slug = request.path_params["slug"]
    verb = request.path_params["action"]
    try:
        if verb == "approve":
            await asyncio.to_thread(automation.approve, slug)
            runner.start_auto_batch([slug])
        elif verb == "reject":
            await asyncio.to_thread(automation.reject, slug)
        elif verb in ("resume", "retry"):
            runner.start_auto_batch([slug])
        else:
            raise ValueError("Thao tác không hợp lệ.")
        return JSONResponse({"ok": True})
    except (ValueError, RuntimeError, OSError) as exc:
        return _error(exc)


async def script(request):
    try:
        job = safe_child(load_settings().jobs_path, request.path_params["slug"])
        if not (job / "state.json").is_file():
            raise ValueError("Không tìm thấy job tự động.")
        return JSONResponse({"script": load_json(job / "script.json")})
    except (ValueError, OSError) as exc:
        return _error(exc, 404)


async def events(request):
    from web.server import api_job_events
    return await api_job_events(request)


routes = [
    Route("/api/auto/run", run, methods=["POST"]),
    Route("/api/auto/jobs", jobs),
    Route("/api/auto/status", status),
    Route("/api/auto/settings", settings, methods=["POST"]),
    Route("/api/auto/jobs/{slug}/script", script),
    Route("/api/auto/jobs/{slug}/events", events),
    Route("/api/auto/jobs/{slug}/{action}", action, methods=["POST"]),
]
