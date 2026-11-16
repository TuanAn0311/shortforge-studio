from web import live_reload


def test_revision_tracks_source_but_ignores_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr(live_reload, "ROOT", tmp_path)
    source = tmp_path / "web" / "static" / "app.js"
    source.parent.mkdir(parents=True)
    source.write_text("first", encoding="utf-8")
    monkeypatch.setattr(live_reload, "_next_scan", 0)
    first = live_reload.revision()
    (tmp_path / "output").mkdir()
    (tmp_path / "output" / "video.mp4").write_bytes(b"video")
    monkeypatch.setattr(live_reload, "_next_scan", 0)
    assert live_reload.revision() == first
    source.write_text("new source", encoding="utf-8")
    monkeypatch.setattr(live_reload, "_next_scan", 0)
    assert live_reload.revision() != first


def test_launcher_enables_reload_by_default(monkeypatch):
    import run_ui
    calls = []
    monkeypatch.setattr(run_ui.uvicorn, "run", lambda *args, **kwargs: calls.append((args, kwargs)))
    monkeypatch.setenv("SHORTFORGE_LIVE_RELOAD", "0")
    run_ui.main(["--no-open"])
    assert calls[0][0] == ("web.server:app",)
    assert calls[0][1]["reload"] is True
    run_ui.main(["--no-open", "--no-reload"])
    assert calls[1][1]["reload"] is False
