"""Handle only Windows' reset-during-transport-shutdown callback error."""
import asyncio
import sys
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
        yield
    finally:
        if loop.get_exception_handler() is handler:
            loop.set_exception_handler(previous)
