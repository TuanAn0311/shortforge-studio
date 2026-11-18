from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import copy
from dataclasses import dataclass, field
import json
import os
import time
from pathlib import Path
import shutil
import subprocess
import threading
import traceback
from typing import Any

from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, StreamingResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from ai.brain import default_manual_script
from ai.client import FatalAIError
from core.checks import estimate_seconds, script_warnings, validate_script
from core.config import BASE_DIR, VOICE_OPTIONS, load_settings, save_settings
from core.pipeline import (
    create_manual_job,
    delete_job,
    get_job_detail,
    list_jobs,
    list_music,
    list_outputs,
    load_json,
    log as job_log,
    new_job,
    resolve_render_mode,
    run_idea,
    safe_child,
    save_json,
    step_analyze,
    step_render_video,
    step_write_script,
    write_caption,
)
from media import audio
from media.mascots import list_mascots
from web.posting_routes import routes as posting_routes
from web.auto_routes import routes as auto_routes
from web.asyncio_compat import lifespan
from web.live_reload import api_revision, LiveAssetCache

STATIC_DIR = Path(__file__).resolve().parent / "static"


@dataclass
class RuntimeStatus:
    running: bool = False
    stage: str = ""
    progress: int = 0
    error: str = ""
    subscribers: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = field(default_factory=list)


class JobRunner:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=2)
        self._jobs: dict[str, RuntimeStatus] = {}

    def drain(self):
        """Finish accepted work before releasing the application instance lock."""
        self._pool.shutdown(wait=True)
        # Permit repeated lifespan cycles (e.g. embedded clients) without stale executors.
        self._pool = ThreadPoolExecutor(max_workers=2)

    def get_status(self, slug: str) -> dict[str, Any]:
        with self._lock:
            st = self._jobs.get(slug)
            if not st:
                return {"running": False, "stage": "", "progress": 0, "error": ""}
            return {
                "running": st.running,
                "stage": st.stage,
                "progress": st.progress,
                "error": st.error,
            }

    def subscribe(self, slug: str, loop: asyncio.AbstractEventLoop) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        with self._lock:
            st = self._jobs.setdefault(slug, RuntimeStatus())
            st.subscribers.append((loop, q))
        return q

    def unsubscribe(self, slug: str, q: asyncio.Queue) -> None:
        with self._lock:
            st = self._jobs.get(slug)
            if st:
                st.subscribers = [(lp, sub) for lp, sub in st.subscribers if sub is not q]

    def _emit(self, slug: str, event: str, payload: dict[str, Any]) -> None:
        with self._lock:
            st = self._jobs.get(slug)
            subs = list(st.subscribers) if st else []
        msg = f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        for lp, q in subs:
            try:
                lp.call_soon_threadsafe(self._enqueue, q, msg)
            except RuntimeError:
                pass

    @staticmethod
    def _enqueue(queue: asyncio.Queue, message: str) -> None:
        # Execute on the subscriber's event loop. Prefer recent progress and done
        # events over stale messages without raising QueueFull in a callback.
        if queue.full():
            queue.get_nowait()
        queue.put_nowait(message)

    def start(self, slug: str, stage: str, force: bool = False) -> None:
        if stage not in ("all", "analyze", "script", "render"):
            raise ValueError("Giai đoạn chạy không hợp lệ.")
        with self._lock:
            st = self._jobs.setdefault(slug, RuntimeStatus())
            if st.running:
                raise RuntimeError("Job này đang chạy, vui lòng đợi xong.")
            if sum(item.running for item in self._jobs.values()) >= 100:
                raise RuntimeError("Đã có 100 job đang xử lý hoặc chờ; hãy đợi trước khi thêm.")
            st.running = True
            st.stage = "Đang khởi chạy..."
            st.progress = 2
            st.error = ""

        self._emit(slug, "status", self.get_status(slug))
        self._pool.submit(self._run_worker, slug, stage, force)

    def start_auto_batch(self, slugs: list[str]) -> None:
        from core import automation
        with self._lock:
            if any(self._jobs.get(slug, RuntimeStatus()).running for slug in slugs):
                raise RuntimeError("Một job đang chạy; hãy đợi hoặc thử lại.")
            if sum(item.running for item in self._jobs.values()) + len(slugs) > 100:
                raise RuntimeError("Hàng chờ tối đa 100 job; hãy đợi trước khi thêm.")
            for slug in slugs:
                st = self._jobs.setdefault(slug, RuntimeStatus())
                st.running, st.stage, st.progress, st.error = True, "Đang chờ", 0, ""

        def worker():
            for pos, slug in enumerate(slugs):
                def progress(label: str, pct: int) -> None:
                    with self._lock:
                        st = self._jobs[slug]
                        st.stage, st.progress = label, pct
                    self._emit(slug, "status", self.get_status(slug))
                try:
                    state = automation.run_job(slug, on_progress=progress)
                    fatal = False
                    error = state.get("error") or ""
                    if state["script"] == "needs_review":
                        error = "Kịch bản chờ duyệt"
                except FatalAIError:
                    fatal, error = True, "Lỗi xác thực AI; kiểm tra API key."
                except Exception as exc:
                    fatal, error = False, str(exc)
                with self._lock:
                    st = self._jobs[slug]
                    st.running, st.error = False, error
                    st.progress = 100 if not error else st.progress
                    st.stage = "Hoàn tất" if not error else "Cần xử lý"
                self._emit(slug, "done", {"ok": not error, **self.get_status(slug)})
                if fatal:
                    with self._lock:
                        for pending in slugs[pos+1:]:
                            self._jobs[pending].running = False
                            self._jobs[pending].stage = "Dừng do lỗi xác thực AI"
                    break
        self._pool.submit(worker)

    def _run_worker(self, slug: str, stage: str, force: bool) -> None:
        job_dir = None

        def on_log(line: str) -> None:
            self._emit(slug, "log", {"line": line})

        def on_progress(stage_label: str, pct: int) -> None:
            with self._lock:
                st = self._jobs[slug]
                st.stage = stage_label
                st.progress = pct
            self._emit(slug, "status", self.get_status(slug))

        try:
            settings = load_settings()
            job_dir = safe_child(settings.jobs_path, slug)
            idea = (job_dir / "idea.txt").read_text(encoding="utf-8").strip() if (job_dir / "idea.txt").exists() else slug
            if stage == "analyze":
                step_analyze(idea, job_dir, settings, on_log, on_progress, force=True)
                on_progress("Đã phân tích brief", 100)
            elif stage == "script":
                brief_path = job_dir / "brief.json"
                if not brief_path.exists() or force:
                    brief = step_analyze(idea, job_dir, settings, on_log, on_progress, force=force)
                else:
                    brief = load_json(brief_path)
                cfg = step_write_script(brief, job_dir, settings, on_log, on_progress, force=True)
                write_caption(job_dir, cfg, brief)
                on_progress("Đã tạo kịch bản", 100)
            elif stage == "render":
                script_path = job_dir / "script.json"
                if not script_path.exists():
                    raise FileNotFoundError("Chưa có script.json để render.")
                cfg = load_json(script_path)
                step_render_video(cfg, job_dir, settings, on_log, on_progress, force=True)
            else:
                run_idea(idea, job_dir, settings, on_log, on_progress, force=force)

            with self._lock:
                st = self._jobs[slug]
                st.running = False
                st.progress = 100
                st.stage = "Hoàn tất"
            self._emit(slug, "done", {"ok": True, **self.get_status(slug)})
        except Exception as e:
            msg = str(e)
            try:
                if job_dir is not None:
                    job_log(job_dir, f"lỗi: {msg}", on_log)
                    if not isinstance(e, FatalAIError):
                        job_log(job_dir, traceback.format_exc(), on_log)
            except OSError:
                pass  # A disk/log failure must still release the running state.
            with self._lock:
                st = self._jobs[slug]
                st.running = False
                st.error = msg
                st.stage = "Lỗi"
            self._emit(slug, "done", {"ok": False, **self.get_status(slug)})


runner = JobRunner()


def _err(msg: str, code: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=code)


async def index(request):
    return FileResponse(STATIC_DIR / "index.html")


async def api_health(request):
    s = load_settings()
    return JSONResponse({
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
        "ai_provider": s.ai_provider,
        "has_anthropic_key": bool(s.effective_anthropic_key()),
        "has_openai_key": bool(s.effective_openai_key()),
    })


async def api_get_settings(request):
    s = load_settings()
    from media.vieneu_audio import voice_options
    return JSONResponse({
        "settings": s.to_public_dict(),
        "voices": VOICE_OPTIONS,
        "vieneu_voices": voice_options(s),
        "mascots": list_mascots(),
    })


async def api_update_settings(request):
    try:
        body = await request.json()
        s = save_settings(body)
        return JSONResponse({"settings": s.to_public_dict(), "voices": VOICE_OPTIONS})
    except (ValueError, TypeError) as e:
        return _err(f"Dữ liệu cài đặt không hợp lệ: {e}")


async def api_mascots(request):
    from media.mascots import list_mascots
    from media.cream_renderer import ALL_LAYOUTS
    return JSONResponse({"mascots": list_mascots(), "layouts": list(ALL_LAYOUTS)})


async def api_encoders(request):
    from media.encoding import ENCODERS, encoder_available
    available = await asyncio.to_thread(lambda: {enc: encoder_available(enc) for enc in ENCODERS})
    return JSONResponse({"encoders": available})


async def api_scene_preview(request):
    from media.preview import preview_frame
    started = time.perf_counter()
    try:
        settings = load_settings()
        job = safe_child(settings.jobs_path, request.path_params["slug"])
        if not job.is_dir():
            return _err("Không tìm thấy job.", 404)
        body = await request.json()
        cfg = body.get("script")
        if cfg is None:
            cfg = load_json(job / "script.json")
        data, source, duration = await asyncio.to_thread(
            preview_frame, cfg, settings, job, int(body.get("scene", 0)), float(body.get("time", 0.8)))
        return Response(data, media_type="image/png", headers={"Cache-Control": "no-store",
                        "X-Preview-Timing": source, "X-Scene-Duration": str(duration),
                        "Server-Timing": f"compose;dur={(time.perf_counter() - started) * 1000:.1f}"})
    except (ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        return _err(f"Không thể xem trước: {exc}")
    except FileNotFoundError:
        return _err("Chưa có kịch bản.", 404)


async def api_generate_metadata(request):
    from ai.brain import generate_publishing
    from core.publishing import publishing_metadata
    try:
        settings = load_settings()
        job = safe_child(settings.jobs_path, request.path_params["slug"])
        if not job.is_dir():
            return _err("Không tìm thấy job.", 404)
        body = await request.json()
        cfg = body.get("script") or load_json(job / "script.json")
        errors = validate_script(cfg, settings, strict_scene_count=False, strict_duration=False)
        if errors:
            return _err("; ".join(errors))
        cfg["publishing"] = await asyncio.to_thread(generate_publishing, cfg, settings)
        return JSONResponse({"metadata": publishing_metadata(cfg)})
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        return _err(str(exc))
    except Exception:
        return _err("Không tạo được metadata. Kiểm tra cấu hình AI và kết nối.", 502)


async def api_download_metadata(request):
    try:
        job = safe_child(load_settings().jobs_path, request.path_params["slug"])
        path = job / "metadata.json"
        if not path.is_file():
            return _err("Chưa có metadata.", 404)
        return FileResponse(path, media_type="application/json", filename=f"{job.name}.metadata.json")
    except ValueError as exc:
        return _err(str(exc))


async def api_topics(request):
    topics_file = BASE_DIR / "topics.txt"
    if not topics_file.exists():
        return JSONResponse({"topics": []})
    lines = [
        ln.strip()
        for ln in topics_file.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    return JSONResponse({"topics": lines})


async def api_list_jobs(request):
    s = load_settings()
    jobs = list_jobs(s)
    for j in jobs:
        rt = runner.get_status(j["slug"])
        j.update(rt)
        if rt["running"]:
            j["status"] = "running"
    return JSONResponse({"jobs": jobs})


async def api_create_job(request):
    body = await request.json()
    if not isinstance(body.get("idea", ""), str):
        return _err("Ý tưởng phải là chuỗi văn bản.")
    idea = str(body.get("idea", "")).strip()
    mode = str(body.get("mode", "full_auto")).strip()
    if mode not in ("manual", "script_only", "draft", "full_auto"):
        return _err("Chế độ tạo video không hợp lệ.")
    if "auto_render" in body and not isinstance(body["auto_render"], bool):
        return _err("auto_render phải là true/false.")
    if not idea:
        return _err("Vui lòng nhập ý tưởng video.")

    s = load_settings()
    try:
        if mode == "manual":
            script_cfg = body.get("script") or default_manual_script(idea)
            job_dir = create_manual_job(idea, script_cfg, s)
            slug = job_dir.name
            if body.get("auto_render"):
                runner.start(slug, "render", force=True)
        elif mode == "script_only":
            job_dir = new_job(idea, s)
            slug = job_dir.name
            runner.start(slug, "script", force=True)
        elif mode == "draft":
            job_dir = new_job(idea, s)
            slug = job_dir.name
        else:
            job_dir = new_job(idea, s)
            slug = job_dir.name
            runner.start(slug, "all", force=False)
        return JSONResponse({"slug": slug, "job": get_job_detail(slug, s)})
    except Exception as e:
        return _err(str(e))


async def api_batch_jobs(request):
    body = await request.json()
    raw_ideas = body.get("ideas") or []
    mode = str(body.get("mode", "full_auto"))
    if not isinstance(raw_ideas, list) or len(raw_ideas) > 100 or any(not isinstance(x, str) for x in raw_ideas):
        return _err("Cần danh sách tối đa 100 ý tưởng dạng văn bản.")
    if mode not in ("script_only", "full_auto", "draft"):
        return _err("Chế độ tạo hàng loạt không hợp lệ.")
    ideas = [str(x).strip() for x in raw_ideas if str(x).strip() and not str(x).strip().startswith("#")]
    if not ideas:
        return _err("Danh sách ý tưởng trống.")

    s = load_settings()
    created: list[str] = []
    for idea in ideas:
        job_dir = new_job(idea, s)
        slug = job_dir.name
        created.append(slug)
        if mode == "script_only":
            runner.start(slug, "script", force=True)
        elif mode == "full_auto":
            runner.start(slug, "all", force=False)
    return JSONResponse({"created": created})


async def api_batch_scripts(request):
    try:
        body = await request.json()
    except Exception:
        return _err("Dữ liệu JSON không hợp lệ.")

    raw_items = body.get("items")
    auto_render = body.get("auto_render", True)
    if not isinstance(auto_render, bool):
        return _err("auto_render phải là true/false.")
    if not isinstance(raw_items, list) or not raw_items or len(raw_items) > 100:
        return _err("Danh sách script trống.")

    s = load_settings()
    prepared: list[tuple[str, dict[str, Any]]] = []
    for idx, entry in enumerate(raw_items, 1):
        if not isinstance(entry, dict):
            return _err(f"Script #{idx}: phải là JSON object.")

        if isinstance(entry.get("script"), dict) and "scenes" not in entry:
            script_cfg = copy.deepcopy(entry["script"])
            raw_idea = str(entry.get("idea") or "").strip()
        else:
            script_cfg = copy.deepcopy(entry)
            raw_idea = str(entry.get("idea") or "").strip()

        if script_cfg.get("title") and not isinstance(script_cfg["title"], dict):
            return _err(f"Script #{idx}: title phải là object.")
        title_text = str((script_cfg.get("title") or {}).get("text") or "").strip()
        caption_text = str(script_cfg.get("caption") or "").strip()
        idea = raw_idea or title_text or caption_text[:50] or f"Script {idx}"

        errs = validate_script(script_cfg, s, strict_scene_count=False, strict_duration=False)
        if errs:
            return _err(f"Script #{idx} ({idea}): {'; '.join(errs)}")
        prepared.append((idea, script_cfg))

    created: list[str] = []
    for idea, script_cfg in prepared:
        job_dir = create_manual_job(idea, script_cfg, s)
        slug = job_dir.name
        created.append(slug)
        if auto_render:
            runner.start(slug, "render", force=True)

    return JSONResponse({"created": created, "count": len(created)})


async def api_get_job(request):
    slug = request.path_params["slug"]
    s = load_settings()
    try:
        detail = get_job_detail(slug, s)
        detail["runtime"] = runner.get_status(slug)
        return JSONResponse(detail)
    except (FileNotFoundError, ValueError) as e:
        return _err(str(e), 404)


async def api_save_script(request):
    slug = request.path_params["slug"]
    s = load_settings()
    try:
        job_dir = safe_child(s.jobs_path, slug)
        if not job_dir.is_dir():
            return _err("Không tìm thấy job.", 404)
        body = await request.json()
        script = body.get("script")
        if not isinstance(script, dict):
            return _err("Dữ liệu script phải là JSON object.")

        errs = validate_script(script, s, strict_scene_count=False, strict_duration=False)
        if errs:
            return _err("; ".join(errs))

        save_json(job_dir / "script.json", script)
        brief = load_json(job_dir / "brief.json") if (job_dir / "brief.json").exists() else {}
        write_caption(job_dir, script, brief)
        if (job_dir / "final.mp4").is_file():
            s.output_path.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(job_dir / "caption.txt", s.output_path / f"{slug}.txt")
            shutil.copyfile(job_dir / "metadata.json", s.output_path / f"{slug}.metadata.json")
        return JSONResponse({
            "ok": True,
            "script": script,
            "est_duration": round(estimate_seconds(script, s), 1),
            "warnings": script_warnings(script, s),
        })
    except ValueError as e:
        return _err(str(e))


async def api_save_brief(request):
    slug = request.path_params["slug"]
    s = load_settings()
    try:
        job_dir = safe_child(s.jobs_path, slug)
        if not job_dir.is_dir():
            return _err("Không tìm thấy job.", 404)
        body = await request.json()
        brief = body.get("brief")
        if not isinstance(brief, dict):
            return _err("Brief phải là JSON object.")
        save_json(job_dir / "brief.json", brief)
        return JSONResponse({"ok": True, "brief": brief})
    except ValueError as e:
        return _err(str(e))


async def api_save_caption(request):
    slug = request.path_params["slug"]
    s = load_settings()
    try:
        job_dir = safe_child(s.jobs_path, slug)
        if not job_dir.is_dir():
            return _err("Không tìm thấy job.", 404)
        body = await request.json()
        caption = str(body.get("caption", ""))
        (job_dir / "caption.txt").write_text(caption, encoding="utf-8")
        out_txt = s.output_path / f"{slug}.txt"
        if out_txt.parent.is_dir() and (job_dir / "final.mp4").exists():
            out_txt.write_text(caption, encoding="utf-8")
        return JSONResponse({"ok": True})
    except ValueError as e:
        return _err(str(e))


async def api_run_job(request):
    slug = request.path_params["slug"]
    s = load_settings()
    try:
        job_dir = safe_child(s.jobs_path, slug)
        if not job_dir.is_dir():
            return _err("Không tìm thấy job.", 404)
        body = await request.json() if (await request.body()) else {}
        stage = str(body.get("stage", "all"))
        force = bool(body.get("force", True))
        runner.start(slug, stage, force=force)
        return JSONResponse({"ok": True, "runtime": runner.get_status(slug)})
    except Exception as e:
        return _err(str(e))


async def api_delete_job(request):
    slug = request.path_params["slug"]
    if runner.get_status(slug)["running"]:
        return _err("Không thể xóa job đang chạy.")
    try:
        delete_job(slug, load_settings())
        return JSONResponse({"ok": True})
    except (FileNotFoundError, ValueError) as e:
        return _err(str(e), 404)


async def api_job_events(request):
    slug = request.path_params["slug"]
    loop = asyncio.get_running_loop()
    q = runner.subscribe(slug, loop)

    async def gen():
        try:
            init = json.dumps(runner.get_status(slug), ensure_ascii=False)
            yield f"event: status\ndata: {init}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(q.get(), timeout=15.0)
                    yield msg
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            runner.unsubscribe(slug, q)

    return StreamingResponse(gen(), media_type="text/event-stream")


def _parse_speed(request) -> float:
    raw = str(request.query_params.get("speed") or "1").strip().lower().rstrip("x")
    if not raw:
        return 1.0
    try:
        speed = float(raw)
    except ValueError:
        raise ValueError("Tốc độ tải về không hợp lệ.")
    if not 0.5 <= speed <= 2.5:
        raise ValueError("Tốc độ tải về phải từ 0.5x đến 2.5x.")
    return speed


def _speed_tag(speed: float) -> str:
    return f"{speed:.2f}".rstrip("0").rstrip(".")


async def api_job_video(request):
    slug = request.path_params["slug"]
    s = load_settings()
    try:
        speed = _parse_speed(request)
        download = str(request.query_params.get("download") or "").lower() in ("1", "true", "yes")
        job_dir = safe_child(s.jobs_path, slug)
        video = job_dir / "final.mp4"
        if not video.exists():
            return _err("Chưa có video.", 404)
        if abs(speed - 1.0) >= 0.01:
            tag = _speed_tag(speed)
            cached = job_dir / "work" / f"final_speed_{tag}.mp4"
            serve_path = Path(await asyncio.to_thread(audio.export_with_speed, str(video), str(cached), speed))
            dl_name = f"{slug}_{tag}x.mp4" if download else None
        else:
            serve_path = video
            dl_name = f"{slug}.mp4" if download else None
        return FileResponse(serve_path, media_type="video/mp4", filename=dl_name)
    except ValueError as e:
        return _err(str(e), 400)
    except Exception as e:
        return _err(f"Lỗi xử lý tốc độ video: {e}", 500)


async def api_list_outputs(request):
    return JSONResponse({"outputs": list_outputs(load_settings())})


async def api_output_thumbnail(request):
    from media.thumbnails import thumbnail
    try:
        path = await asyncio.to_thread(thumbnail, request.path_params["filename"], load_settings())
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-cache"})
    except ValueError as exc:
        return _err(str(exc), 404)
    except Exception:
        return _err("Không tạo được ảnh thu nhỏ từ video.", 500)


async def api_get_output(request):
    filename = request.path_params["filename"]
    s = load_settings()
    try:
        speed = _parse_speed(request)
        path = safe_child(s.output_path, filename)
        if not path.is_file():
            return _err("Không tìm thấy file.", 404)
        if abs(speed - 1.0) >= 0.01:
            tag = _speed_tag(speed)
            cached = s.output_path / ".speed_cache" / f"{path.stem}_x{tag}.mp4"
            serve_path = Path(await asyncio.to_thread(audio.export_with_speed, str(path), str(cached), speed))
            dl_name = f"{path.stem}_{tag}x.mp4"
        else:
            serve_path = path
            dl_name = filename
        return FileResponse(serve_path, media_type="video/mp4", filename=dl_name)
    except ValueError as e:
        return _err(str(e), 400)
    except Exception as e:
        return _err(f"Lỗi xử lý tốc độ video: {e}", 500)


async def api_delete_output(request):
    filename = request.path_params["filename"]
    s = load_settings()
    try:
        path = safe_child(s.output_path, filename)
        if path.is_file():
            path.unlink()
        txt = path.with_suffix(".txt")
        if txt.is_file():
            txt.unlink()
        cache_dir = s.output_path / ".speed_cache"
        if cache_dir.is_dir():
            for cp in cache_dir.glob(f"{path.stem}_x*.mp4"):
                cp.unlink()
        return JSONResponse({"ok": True})
    except ValueError as e:
        return _err(str(e), 404)


async def api_list_music(request):
    return JSONResponse({"music": list_music(load_settings())})


async def api_upload_music(request):
    from starlette.datastructures import UploadFile
    from starlette.exceptions import HTTPException
    from core.storage import temporary_output
    limit = 100 * 1024 * 1024
    try:
        async with request.form(max_files=1, max_fields=4) as form:
            up = form.get("file")
            if not isinstance(up, UploadFile) or not up.filename:
                return _err("Hãy chọn file âm thanh.")
            if Path(up.filename).suffix.lower() not in (".mp3", ".wav", ".m4a"):
                return _err("Chỉ hỗ trợ .mp3, .wav, .m4a.")
            settings = load_settings()
            settings.music_path.mkdir(parents=True, exist_ok=True)
            filename = Path(up.filename).name
            dest = safe_child(settings.music_path, filename)
            with temporary_output(dest) as temporary:
                size = 0
                with open(temporary, "wb") as stream:
                    while chunk := await up.read(1024 * 1024):
                        size += len(chunk)
                        if size > limit:
                            raise HTTPException(413, "File nhạc vượt giới hạn 100 MB.")
                        await asyncio.to_thread(stream.write, chunk)
                try:
                    await asyncio.to_thread(audio.probe_duration, temporary)
                except (ValueError, OSError, subprocess.SubprocessError):
                    raise ValueError("File âm thanh không hợp lệ.") from None
            return JSONResponse({"ok": True, "filename": filename})
    except HTTPException as exc:
        return _err(str(exc.detail), exc.status_code)
    except ValueError:
        return _err("File âm thanh hoặc yêu cầu upload không hợp lệ.")
    except OSError:
        return _err("Không lưu được nhạc. Kiểm tra dung lượng đĩa và quyền truy cập.", 503)


async def api_get_music(request):
    filename = request.path_params["filename"]
    s = load_settings()
    try:
        path = safe_child(s.music_path, filename)
        if not path.is_file():
            return _err("Không tìm thấy nhạc.", 404)
        return FileResponse(path)
    except ValueError as e:
        return _err(str(e), 404)


async def api_delete_music(request):
    filename = request.path_params["filename"]
    s = load_settings()
    try:
        path = safe_child(s.music_path, filename)
        if path.is_file():
            path.unlink()
        return JSONResponse({"ok": True})
    except ValueError as e:
        return _err(str(e), 404)


async def api_list_sfx(request):
    s = load_settings()
    items = []
    for p in sorted(s.sfx_path.glob("*.wav")):
        items.append({"filename": p.name, "size": p.stat().st_size})
    return JSONResponse({"sfx": items})


async def api_get_sfx(request):
    filename = request.path_params["filename"]
    s = load_settings()
    try:
        path = safe_child(s.sfx_path, filename)
        if not path.is_file():
            return _err("Không tìm thấy SFX.", 404)
        return FileResponse(path, media_type="audio/wav")
    except ValueError as e:
        return _err(str(e), 404)


async def api_delete_sfx(request):
    try:
        path = safe_child(load_settings().sfx_path, request.path_params["filename"])
        if path.suffix.lower() != ".wav" or not path.is_file():
            return _err("Không tìm thấy SFX.", 404)
        path.unlink()
        return JSONResponse({"ok": True})
    except (ValueError, OSError):
        return _err("Không xóa được SFX. Hãy dừng phát âm thanh rồi thử lại.", 400)


async def api_regen_sfx(request):
    s = load_settings()
    audio.ensure_sfx(s, overwrite=True)
    return JSONResponse({"ok": True})


routes = [
    Route("/api/dev/revision", api_revision),
    *posting_routes,
    *auto_routes,
    Route("/", index),
    Route("/api/health", api_health),
    Route("/api/settings", api_get_settings, methods=["GET"]),
    Route("/api/settings", api_update_settings, methods=["PUT"]),
    Route("/api/topics", api_topics),
    Route("/api/mascots", api_mascots),
    Route("/api/encoders", api_encoders),
    Route("/api/jobs", api_list_jobs, methods=["GET"]),
    Route("/api/jobs", api_create_job, methods=["POST"]),
    Route("/api/jobs/batch", api_batch_jobs, methods=["POST"]),
    Route("/api/jobs/batch_scripts", api_batch_scripts, methods=["POST"]),
    Route("/api/jobs/{slug}", api_get_job, methods=["GET"]),
    Route("/api/jobs/{slug}", api_delete_job, methods=["DELETE"]),
    Route("/api/jobs/{slug}/script", api_save_script, methods=["PUT"]),
    Route("/api/jobs/{slug}/preview", api_scene_preview, methods=["POST"]),
    Route("/api/jobs/{slug}/metadata", api_download_metadata, methods=["GET"]),
    Route("/api/jobs/{slug}/metadata", api_generate_metadata, methods=["POST"]),
    Route("/api/jobs/{slug}/brief", api_save_brief, methods=["PUT"]),
    Route("/api/jobs/{slug}/caption", api_save_caption, methods=["PUT"]),
    Route("/api/jobs/{slug}/run", api_run_job, methods=["POST"]),
    Route("/api/jobs/{slug}/events", api_job_events, methods=["GET"]),
    Route("/api/jobs/{slug}/video", api_job_video, methods=["GET"]),
    Route("/api/outputs", api_list_outputs, methods=["GET"]),
    Route("/api/outputs/{filename}/thumbnail", api_output_thumbnail, methods=["GET"]),
    Route("/api/outputs/{filename}", api_get_output, methods=["GET"]),
    Route("/api/outputs/{filename}", api_delete_output, methods=["DELETE"]),
    Route("/api/music", api_list_music, methods=["GET"]),
    Route("/api/music/upload", api_upload_music, methods=["POST"]),
    Route("/api/music/{filename}", api_get_music, methods=["GET"]),
    Route("/api/music/{filename}", api_delete_music, methods=["DELETE"]),
    Route("/api/sfx", api_list_sfx, methods=["GET"]),
    Route("/api/sfx/regenerate", api_regen_sfx, methods=["POST"]),
    Route("/api/sfx/{filename}", api_get_sfx, methods=["GET"]),
    Route("/api/sfx/{filename}", api_delete_sfx, methods=["DELETE"]),
    Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"),
]

app = Starlette(debug=False, routes=routes, lifespan=lifespan)
app.add_middleware(LiveAssetCache)
from web.json_validation import JSONValidation
app.add_middleware(JSONValidation)
from web.request_guard import LocalRequestGuard
app.add_middleware(LocalRequestGuard)
if os.getenv("SHORTFORGE_PRODUCTION") == "1":
    from starlette.middleware.trustedhost import TrustedHostMiddleware
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])
