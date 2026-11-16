"""HTTP routes for the posting tab."""
from __future__ import annotations

import asyncio
from pathlib import Path

from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.routing import Route

from core import posting


def error(exc: Exception, status: int = 400):
    if isinstance(exc, posting.q.QueueBusyError):
        return JSONResponse({"code": "queue_busy", "error": str(exc)}, status_code=503, headers={"Retry-After": "2"})
    return JSONResponse({"code": getattr(exc, "code", "invalid_request"), "error": str(exc)}, status_code=status)


def storage_error():
    return JSONResponse({"code": "queue_write_failed",
                         "error": "Không ghi được hàng đợi. Hãy đóng chương trình đang mở posts.json rồi thử lại."},
                        status_code=503)


async def sources(request):
    try:
        return JSONResponse({"sources": await asyncio.to_thread(posting.sources)})
    except posting.q.QueueBusyError as exc:
        return error(exc)
    except Exception:
        return error(ValueError("Không tải được danh sách video. Hãy thử lại."), 500)


async def posts(request):
    try:
        return JSONResponse({"posts": await asyncio.to_thread(posting.list_posts)})
    except posting.q.QueueBusyError as exc:
        return error(exc)
    except Exception:
        return error(ValueError("Không tải được hàng đợi. Hãy thử lại."), 500)


async def status(request):
    return JSONResponse(posting.status())


async def sync(request):
    from core.facebook_sync import sync as sync_facebook
    try:
        return JSONResponse(await asyncio.to_thread(sync_facebook))
    except posting.PostingError as exc:
        return error(exc)
    except OSError:
        return storage_error()


async def preview(request):
    try:
        body = await request.json()
        rows = await asyncio.to_thread(posting.preview, body.get("videos"), body.get("start_date"),
                                       body.get("slots"), body.get("skip_weekends", False))
        return JSONResponse({"rows": rows})
    except (posting.PostingError, TypeError, AttributeError, ValueError) as exc:
        return error(exc)


async def schedule(request):
    try:
        body = await request.json()
        result = await asyncio.to_thread(posting.schedule, body.get("videos"), body.get("publish_at"))
        return JSONResponse(result)
    except (posting.PostingError, TypeError, AttributeError, ValueError) as exc:
        return error(exc)
    except OSError:
        return storage_error()


async def submit(request):
    try:
        body = await request.json()
        if body.get("dry_run") is not True and body.get("confirmed") is not True:
            raise posting.PostingError("confirmation_required", "Cần xác nhận rõ trước khi gửi video lên Facebook.")
        result = await asyncio.to_thread(posting.submit, body.get("dry_run") is True)
        return JSONResponse({"results": result})
    except (posting.PostingError, TypeError, AttributeError, ValueError) as exc:
        return error(exc)
    except OSError:
        return storage_error()


async def submit_selected(request):
    try:
        body = await request.json()
        indices = body.get("indices")
        if body.get("confirmed") is not True or not isinstance(indices, list) or not indices or len(indices) > 100:
            raise posting.PostingError("invalid_request", "Cần xác nhận và chọn từ 1 đến 100 video.")
        if any(not isinstance(i, int) or isinstance(i, bool) for i in indices) or len(set(indices)) != len(indices):
            raise posting.PostingError("invalid_request", "Danh sách bài gửi không hợp lệ.")
        results = []
        for idx in indices:
            try:
                item = await asyncio.to_thread(posting.submit_one, idx)
                results.append({"idx": idx, "status": item["status"], "fb_video_id": item.get("fb_video_id"),
                                "error": item.get("error")})
            except posting.PostingError as exc:
                results.append({"idx": idx, "status": "failed", "error": str(exc), "code": exc.code})
        return JSONResponse({"results": results})
    except (posting.PostingError, TypeError, AttributeError, ValueError) as exc:
        return error(exc)
    except OSError:
        return storage_error()


async def publish_now(request):
    try:
        body = await request.json()
        if body.get("confirmed") is not True:
            raise posting.PostingError("confirmation_required", "Cần xác nhận rõ trước khi đăng ngay.")
        item = await asyncio.to_thread(posting.publish_now, body.get("video"))
        return JSONResponse({"post": item})
    except (posting.PostingError, TypeError, AttributeError, ValueError) as exc:
        return error(exc)
    except OSError:
        return storage_error()


async def change(request):
    try:
        body = await request.json()
        item = await asyncio.to_thread(posting.change, int(request.path_params["idx"]),
                                       request.path_params["action"], body.get("publish_at"))
        return JSONResponse({"post": item})
    except (posting.PostingError, TypeError, AttributeError, ValueError) as exc:
        return error(exc)
    except OSError:
        return storage_error()


def post_path(idx: str) -> Path:
    try:
        item = posting.list_posts()[int(idx)]
        return posting.output_video(item["video"])
    except (IndexError, ValueError, posting.PostingError):
        raise posting.PostingError("not_found", "Không tìm thấy video trong hàng đợi.") from None


async def video(request):
    try:
        return FileResponse(await asyncio.to_thread(post_path, request.path_params["idx"]), media_type="video/mp4")
    except posting.PostingError as exc:
        return error(exc, 404)


async def caption(request):
    try:
        path = await asyncio.to_thread(post_path, request.path_params["idx"])
        return PlainTextResponse(path.with_suffix(".txt").read_text(encoding="utf-8"))
    except (posting.PostingError, OSError) as exc:
        return error(exc, 404)


async def source_caption(request):
    try:
        path = posting.output_video(request.path_params["filename"])
        return PlainTextResponse(path.with_suffix(".txt").read_text(encoding="utf-8"))
    except (posting.PostingError, OSError) as exc:
        return error(exc, 404)


routes = [
    Route("/api/posts/sources", sources),
    Route("/api/posts/status", status),
    Route("/api/posts/sync", sync, methods=["POST"]),
    Route("/api/posts/preview", preview, methods=["POST"]),
    Route("/api/posts/schedule", schedule, methods=["POST"]),
    Route("/api/posts/submit", submit, methods=["POST"]),
    Route("/api/posts/submit_selected", submit_selected, methods=["POST"]),
    Route("/api/posts/publish_now", publish_now, methods=["POST"]),
    Route("/api/posts/{idx:int}/caption", caption),
    Route("/api/posts/source_caption/{filename}", source_caption),
    Route("/api/posts/{idx:int}/video", video),
    Route("/api/posts/{idx:int}/{action}", change, methods=["POST"]),
    Route("/api/posts", posts),
]
