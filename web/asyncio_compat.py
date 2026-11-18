"""Handle only Windows' reset-during-transport-shutdown callback error."""
import asyncio
import sys
from core.config import BASE_DIR
from core.file_lock import process_lock
from contextlib import asynccontextmanager


def is_shutdown_reset(context):
    exc = context.get("exception")
    callback = getattr(context.get("handle"), "_callback", None)
    return (isinstance(exc, ConnectionResetError)
            and getattr(exc, "winerror", None) == 10054
            and getattr(callback, "__module__", "") == "asyncio.proactor_events"
            and getattr(callback, "__name__", "") == "_call_connection_lost")


@asynccontextmanager
async def lifespan(app):
    loop = asyncio.get_running_loop()
    previous = loop.get_exception_handler()
    def handler(active_loop, context):
        if is_shutdown_reset(context):
            return
        if previous:
            previous(active_loop, context)
        else:
            active_loop.default_exception_handler(context)
    if sys.platform == "win32":
        loop.set_exception_handler(handler)
    try:
        # One Studio worker owns local jobs; a second server must not recover live work.
        with process_lock(BASE_DIR / 'work' / '.studio.lock', timeout=0):
            from core.recovery import recover_interrupted
            await asyncio.to_thread(recover_interrupted)
            try:
                yield
            finally:
                from web.server import runner
                await asyncio.to_thread(runner.drain)
    finally:
        if loop.get_exception_handler() is handler:
            loop.set_exception_handler(previous)
