"""Focused regressions for local persistence, workers and browser write protection."""
import asyncio
import json
from unittest.mock import patch

import pytest
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from core import config
from core.storage import write_json
from web.request_guard import LocalRequestGuard
from web.server import JobRunner, RuntimeStatus


def test_failed_replacement_preserves_existing_json(tmp_path):
    target = tmp_path / "state.json"
    write_json(target, {"version": 1})
    with patch("core.storage.os.replace", side_effect=PermissionError), pytest.raises(PermissionError):
        write_json(target, {"version": 2})
    assert json.loads(target.read_text()) == {"version": 1}
    assert list(tmp_path.iterdir()) == [target]


def test_invalid_json_never_overwrites_existing_file(tmp_path):
    target = tmp_path / "state.json"
    write_json(target, {"version": 1})
    with pytest.raises(ValueError):
        write_json(target, {"invalid": float("nan")})
    assert json.loads(target.read_text()) == {"version": 1}


def test_nonfinite_settings_never_saved(tmp_path, monkeypatch):
    target = tmp_path / "settings.json"
    monkeypatch.setattr(config, "SETTINGS_FILE", target)
    with pytest.raises(ValueError):
        config.save_settings({"pad": "nan"})
    assert not target.exists()


def test_full_event_queue_keeps_latest_event():
    queue = asyncio.Queue(maxsize=1)
    queue.put_nowait("old progress")
    JobRunner._enqueue(queue, "done")
    assert queue.get_nowait() == "done"


def test_setup_failure_releases_job_claim():
    runner = JobRunner()
    runner._jobs["example"] = RuntimeStatus(running=True)
    try:
        with patch("web.server.load_settings", side_effect=OSError("disk unavailable")):
            runner._run_worker("example", "all", False)
        assert runner.get_status("example")["running"] is False
        assert runner.get_status("example")["error"] == "disk unavailable"
    finally:
        runner._pool.shutdown()


def test_unknown_stage_never_starts_pipeline():
    runner = JobRunner()
    try:
        with pytest.raises(ValueError):
            runner.start("example", "typo")
        assert not runner.get_status("example")["running"]
    finally:
        runner._pool.shutdown()


def test_cross_site_write_blocked_before_handler():
    async def endpoint(request):
        return JSONResponse({"ok": True})
    app = Starlette(routes=[Route("/api/action", endpoint, methods=["POST"])])
    app.add_middleware(LocalRequestGuard)
    with TestClient(app) as client:
        assert client.post("/api/action", headers={"origin": "https://other.example"}).status_code == 403
        assert client.post("/api/action", headers={"origin": "http://testserver"}).status_code == 200
        assert client.post("/api/action").status_code == 200
        assert client.post("/api/action", headers={"sec-fetch-site": "cross-site"}).status_code == 403
