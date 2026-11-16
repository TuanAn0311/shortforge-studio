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
    parser = argparse.ArgumentParser(description="ShortForge Studio Web UI")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-open", action="store_true", help="Không tự mở trình duyệt")
    parser.add_argument("--no-reload", action="store_true", help="Tắt tự khởi động lại khi sửa mã nguồn")
    args = parser.parse_args(argv)

    url = f"http://{args.host}:{args.port}"
    print(f"Đang mở ShortForge Studio tại {url}")

    if not args.no_open:
        def _open() -> None:
            time.sleep(0.9)
            webbrowser.open(url)
        threading.Thread(target=_open, daemon=True).start()

    os.environ["SHORTFORGE_LIVE_RELOAD"] = "0" if args.no_reload else "1"
    uvicorn.run("web.server:app", host=args.host, port=args.port, log_level="info",
                reload=not args.no_reload,
                reload_dirs=[str(PROJECT_DIR / folder) for folder in ("core", "media", "ai", "web")]
                if not args.no_reload else None)


if __name__ == "__main__":
    main()
