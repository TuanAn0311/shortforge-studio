"""Small development revision endpoint and cache policy for local assets."""
import hashlib
import os
from pathlib import Path
import threading
import time
import uuid

from starlette.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

ROOT = Path(__file__).resolve().parent.parent
_boot = uuid.uuid4().hex
_lock = threading.Lock()
_next_scan = 0.0
_revision = ""


def revision():
    global _next_scan, _revision
    with _lock:
        if time.monotonic() >= _next_scan:
            digest = hashlib.sha256(_boot.encode())
            for folder in ("core", "media", "ai", "web"):
                for path in sorted((ROOT / folder).rglob("*")):
                    if path.suffix not in (".py", ".js", ".css", ".html") or not path.is_file():
                        continue
                    try:
                        stat = path.stat()
                    except OSError:
                        continue
                    digest.update(f"{path.relative_to(ROOT)}:{stat.st_mtime_ns}:{stat.st_size}".encode())
            _revision = digest.hexdigest()[:20]
            _next_scan = time.monotonic() + 1
        return _revision


async def api_revision(request):
    import asyncio
    enabled = os.getenv("SHORTFORGE_LIVE_RELOAD") == "1"
    version = await asyncio.to_thread(revision) if enabled else None
    return JSONResponse({"enabled": enabled, "revision": version}, headers={"Cache-Control": "no-store"})


class LiveAssetCache(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response
