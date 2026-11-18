"""Reconcile interrupted local work at startup without retrying remote writes."""
import logging
import json
from datetime import datetime

from core.config import load_settings
from core.storage import write_json
from core.file_lock import process_running
from scripts import schedule as queue

logger = logging.getLogger(__name__)


def recover_interrupted():
    settings = load_settings()
    recovered = {'uploads': 0, 'renders': 0}
    if queue.QUEUE.exists():
        try:
            with queue.queue_lock():
                items = queue.load_queue()
                for item in items:
                    if item.get('status') == 'submitting' and not process_running(item.get('upload_pid')):
                        item.update(status='needs_review', error='Ứng dụng đã dừng khi đang gửi. Kiểm tra bài trên Facebook trước khi gửi lại.')
                        recovered['uploads'] += 1
                if recovered['uploads']:
                    queue.save_queue(items)
        except (OSError, ValueError):
            logger.warning('Không thể kiểm tra hàng đợi khi khởi động; dữ liệu được giữ nguyên.')
    for path in settings.jobs_path.glob('*/state.json'):
        try:
            state = json.loads(path.read_text(encoding='utf-8'))
            if isinstance(state, dict) and state.get('render') == 'rendering' and not process_running(state.get('worker_pid')):
                state.update(render='failed', stage='render',
                             error='Render bị ngắt khi ứng dụng dừng. Bấm Thử lại để tiếp tục.',
                             message='Render bị gián đoạn', updated_at=datetime.now(queue.TZ).isoformat())
                write_json(path, state)
                recovered['renders'] += 1
        except (OSError, ValueError):
            logger.warning('Không thể phục hồi một job; file được giữ nguyên.')
    return recovered
