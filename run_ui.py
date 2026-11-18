from __future__ import annotations

import argparse
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

def main(argv=None) -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="ShortForge Studio Web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-open", action="store_true", help="Không tự mở trình duyệt")
    parser.add_argument("--no-reload", action="store_true", help="Tắt tự khởi động lại khi sửa mã nguồn")
    parser.add_argument("--production", action="store_true", help="Chạy ổn định trên máy cục bộ, không tự restart")
    args = parser.parse_args(argv)
    if args.production and args.host not in ("127.0.0.1", "localhost", "::1"):
        parser.error("Chế độ production cục bộ chỉ cho phép host loopback.")

    url = f"http://{args.host}:{args.port}"
    print(f"Đang mở ShortForge Studio tại {url}")

    if not args.no_open:
        def _open() -> None:
            time.sleep(0.9)
            webbrowser.open(url)
        threading.Thread(target=_open, daemon=True).start()

    reload_enabled = not (args.no_reload or args.production)
    os.environ["SHORTFORGE_LIVE_RELOAD"] = "1" if reload_enabled else "0"
    os.environ["SHORTFORGE_PRODUCTION"] = "1" if args.production else "0"
    uvicorn.run("web.server:app", host=args.host, port=args.port, log_level="info",
                reload=reload_enabled,
                reload_dirs=[str(PROJECT_DIR / folder) for folder in ("core", "media", "ai", "web")]
                if reload_enabled else None)


if __name__ == "__main__":
    main()
