from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from ai.client import FatalAIError
from core.config import load_settings
from core.pipeline import log, new_job, run_idea


def main() -> None:
    parser = argparse.ArgumentParser(description="Automation Video AI Draw Pipeline")
    parser.add_argument("idea", nargs="*", help="Ý tưởng video")
    parser.add_argument("--file", help="Đọc danh sách ý tưởng từ file văn bản")
    parser.add_argument("--force", action="store_true", help="Chạy lại kể cả khi đã có video")
    parser.add_argument("--ui", action="store_true", help="Mở giao diện Web Studio")
    args = parser.parse_args()

    if args.ui:
        import run_ui
        run_ui.main()
        return

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            ideas = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
    elif args.idea:
        ideas = [" ".join(args.idea)]
    else:
        print(
            "Cách dùng:\n"
            '  python pipeline.py "ý tưởng"\n'
            "  python pipeline.py --file topics.txt\n"
            "  python pipeline.py --ui"
        )
        return

    settings = load_settings()
    for idea in ideas:
        job = new_job(idea, settings)
        for attempt in (1, 2):
            try:
                run_idea(idea, job, settings=settings, force=args.force)
                break
            except FatalAIError as e:
                log(job, f"lỗi cấu hình/API: {e}")
                break
            except Exception as e:
                log(job, f"lỗi lần {attempt}: {e}")
                if attempt == 2:
                    log(job, traceback.format_exc())


if __name__ == "__main__":
    main()
