"""Keep test application instance locks separate from a running user Studio."""
import pytest


@pytest.fixture(autouse=True)
def isolated_studio_lock(tmp_path_factory, monkeypatch):
    import web.asyncio_compat
    monkeypatch.setattr(web.asyncio_compat, 'BASE_DIR', tmp_path_factory.mktemp('studio-instance'))
