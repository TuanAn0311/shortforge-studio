"""Reject browser writes initiated from a different site to the local Studio."""
from urllib.parse import urlsplit

from starlette.responses import JSONResponse


class LocalRequestGuard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            headers = dict(scope.get("headers", []))
            origin = headers.get(b"origin")
            host = headers.get(b"host", b"").decode("latin-1").lower()
            foreign = headers.get(b"sec-fetch-site") == b"cross-site"
            if origin:
                try:
                    parsed = urlsplit(origin.decode("latin-1"))
                    foreign = foreign or parsed.scheme not in ("http", "https") or parsed.netloc.lower() != host
                except ValueError:
                    foreign = True
            if foreign:
                response = JSONResponse({"error": "Yêu cầu từ trang khác bị từ chối. Hãy thao tác trong Studio."}, status_code=403)
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
