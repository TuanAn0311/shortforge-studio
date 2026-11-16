from __future__ import annotations

import argparse
import json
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
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Automation Video AI Draw Pipeline")
    parser.add_argument("idea", nargs="*", help="Ý tưởng video")
    parser.add_argument("--file", help="Đọc danh sách ý tưởng từ file văn bản")
    parser.add_argument("--force", action="store_true", help="Chạy lại kể cả khi đã có video")
    parser.add_argument("--ui", action="store_true", help="Mở giao diện Web Studio")
    parser.add_argument("--auto", action="store_true", help="Chạy luồng tự động có lưu trạng thái")
    parser.add_argument("--resume", action="store_true", help="Tiếp tục các job tự động chưa hoàn tất")
    parser.add_argument("--no-publish", action="store_true", help="Chỉ render, không xếp lịch Facebook")
    parser.add_argument("--dry-run", action="store_true", help="In kế hoạch, không gọi AI/render/Facebook")
    parser.add_argument("--script", help="Kịch bản JSON nhập tay cho một ý tưởng trong chế độ --auto")
    args = parser.parse_args()

    if args.ui:
        import run_ui
        run_ui.main([])
        return

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            ideas = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
    elif args.idea:
        ideas = [" ".join(args.idea)]
    elif args.auto and args.resume:
        ideas = []
    else:
        print(
            "Cách dùng:\n"
            '  python pipeline.py "ý tưởng"\n'
            "  python pipeline.py --file topics.txt\n"
            "  python pipeline.py --ui"
        )
        return

    settings = load_settings()
    if args.auto:
        from core import automation
        mode = "render" if args.no_publish else "render_and_schedule"
        if args.resume:
            slugs = [row["slug"] for row in automation.list_auto(settings)
                     if row.get("render") != "done" or
                     (row.get("mode") == "render_and_schedule" and row.get("publish") not in ("scheduled", "skipped"))]
            if args.dry_run:
                print(json.dumps({"resume": slugs, **automation.dry_plan([], mode, settings)}, ensure_ascii=False, indent=2))
                return
        else:
            if args.dry_run:
                print(json.dumps(automation.dry_plan(ideas, mode, settings), ensure_ascii=False, indent=2))
                return
            manual = json.loads(Path(args.script).read_text(encoding="utf-8")) if args.script else None
            slugs = automation.create(ideas, mode, settings, manual)
        counts = {"success": 0, "needs_review": 0, "error": 0, "scheduled": 0}
        for slug in slugs:
            try:
                state = automation.run_job(slug, settings)
            except FatalAIError:
                print("Lỗi xác thực AI. Kiểm tra API key rồi chạy --auto --resume.", file=sys.stderr)
                return
            if state["script"] == "needs_review":
                counts["needs_review"] += 1
            elif state.get("error") or state["render"] == "failed" or state["publish"] == "failed":
                counts["error"] += 1
            else:
                counts["success"] += 1
            if state["publish"] == "scheduled":
                counts["scheduled"] += 1
        print(json.dumps(counts, ensure_ascii=False))
        return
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
