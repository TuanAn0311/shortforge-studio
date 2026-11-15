from __future__ import annotations

from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import wave

from PIL import Image
import pytest
from starlette.testclient import TestClient

from ai.brain import default_manual_script
from core.config import Settings
from core.publishing import deliver_export, publishing_metadata
from media import cream_renderer, mascots
from media.encoding import select_encoder
from media.preview import preview_frame, timing_key
from media.render_engine import ordered_frames, transition_image
from web.server import app


@pytest.fixture
def studio_client(tmp_path, monkeypatch):
    settings = Settings(jobs_dir=str(tmp_path / "jobs"), output_dir=str(tmp_path / "output"),
                        sfx_dir=str(tmp_path / "sfx"), music_dir=str(tmp_path / "music"))
    monkeypatch.setattr("web.server.load_settings", lambda: settings)
    return TestClient(app), settings


@pytest.mark.parametrize("mode", ["cream", "visual", "stick"])
def test_preview_unsaved_script_uses_renderer_without_tts_or_ffmpeg(studio_client, monkeypatch, mode):
    client, settings = studio_client
    created = client.post("/api/jobs", json={"mode": "manual", "idea": "Preview"}).json()
    cfg = created["job"]["script"]
    cfg["render_mode"] = mode
    for sc in cfg["scenes"]:
        sc.update(pose="stand", layout="figure", mascot="none")
    cfg["scenes"][0]["voice_text"] = "Lời thoại chưa lưu trên trình duyệt"
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("Preview must not launch FFmpeg"))
    response = client.post(f"/api/jobs/{created['slug']}/preview", json={"script": cfg, "scene": 0, "time": 0.7})
    assert response.status_code == 200, response.text[:200] if response.headers.get("content-type") != "image/png" else ""
    assert response.headers["X-Preview-Timing"] == "estimated"
    assert Image.open(BytesIO(response.content)).size == (360, 640)
    saved = client.get(f"/api/jobs/{created['slug']}").json()["script"]
    assert saved["scenes"][0]["voice_text"] != cfg["scenes"][0]["voice_text"]


def test_preview_rejects_invalid_selection_and_malformed_script(studio_client):
    client, _ = studio_client
    slug = client.post("/api/jobs", json={"mode": "manual", "idea": "Invalid"}).json()["slug"]
    for payload in ({"scene": -1}, {"scene": 999}, {"time": -1}, {"time": "NaN"},
                    {"script": []}, {"script": {"scenes": [None]}}):
        assert client.post(f"/api/jobs/{slug}/preview", json=payload).status_code == 400


def test_preview_reuses_tts_timings_only_when_voice_and_narration_match(tmp_path):
    settings = Settings()
    cfg = {"render_mode": "cream", "scenes": [{"voice_text": "Một câu ngắn", "mascot": "none"}]}
    work = tmp_path / "work"
    work.mkdir()
    (work / "timings.json").write_text(json.dumps({"key": timing_key(cfg["scenes"], settings),
        "scenes": [{"duration": 2.4, "_words": [{"text": "Một", "start": 0.1, "dur": 0.3}]}]}), encoding="utf-8")
    _, source, duration = preview_frame(cfg, settings, tmp_path)
    assert source == "tts" and duration == 2.4
    cfg["scenes"][0]["voice_text"] = "Lời thoại thay đổi"
    assert preview_frame(cfg, settings, tmp_path)[1] == "estimated"
    cfg["scenes"][0]["voice_text"] = "Một câu ngắn"
    settings.default_voice = "en-US-GuyNeural"
    assert preview_frame(cfg, settings, tmp_path)[1] == "estimated"


def test_mascot_packs_discovered_and_isolated_by_name(tmp_path, monkeypatch):
    for name, color in (("robot", "red"), ("fox", "blue")):
        folder = tmp_path / name / "poses"
        folder.mkdir(parents=True)
        Image.new("RGBA", (80, 80), color).save(folder / "talk_normal.png")
    monkeypatch.setattr(mascots, "ROOT", tmp_path)
    try:
        packs = mascots.list_mascots()
        assert {p["id"] for p in packs} == {"robot", "fox"}
        assert cream_renderer.mascot_image("talk_normal", "robot").getpixel((0, 0)) == (255, 0, 0, 255)
        assert cream_renderer.mascot_image("talk_normal", "fox").getpixel((0, 0)) == (0, 0, 255, 255)
        assert cream_renderer.mascot_image("missing", "fox").getpixel((0, 0)) == (0, 0, 255, 255)
        with pytest.raises(ValueError):
            mascots.resolve_pose("../fox", "talk_normal")
        with pytest.raises(ValueError):
            mascots.resolve_pose("fox", "../secret")
    finally:
        mascots.pose_paths.cache_clear()
        cream_renderer._mascots.clear()


def test_mascot_speech_uses_word_boundaries_and_optional_blink(tmp_path, monkeypatch):
    pack = tmp_path / "robot"
    pack.mkdir()
    for pose, color in (("talk_normal", "red"), ("talk_open", "green"), ("blink", "blue")):
        Image.new("RGBA", (80, 80), color).save(pack / f"{pose}.png")
    monkeypatch.setattr(mascots, "ROOT", tmp_path)
    mascots.pose_paths.cache_clear()
    try:
        plan = cream_renderer.build_plan([{"duration": 5, "voice_text": "Test", "mascot": "robot",
            "_words": [{"text": "Test", "start": 1, "dur": 0.5}]}])
        seen = []
        original = cream_renderer.mascot_image
        monkeypatch.setattr(cream_renderer, "mascot_image", lambda pose, name: (seen.append(pose), original(pose, name))[1])
        for t in (0.6, 1.01, 1.6, 3.6):
            cream_renderer._draw_mascot(Image.new("RGB", (1080, 1920)), plan[0], t, t)
        assert seen == ["talk_normal", "talk_open", "talk_normal", "blink"]
    finally:
        mascots.pose_paths.cache_clear()
        cream_renderer._mascots.clear()


@pytest.mark.parametrize("style", ["whip_pan", "slide_down", "zoom_blur"])
def test_transition_endpoints_and_intermediate_frame(style):
    old = Image.new("RGB", (60, 100), "red")
    new = Image.new("RGB", old.size, "blue")
    assert transition_image(old, new, 0, style).tobytes() == old.tobytes()
    assert transition_image(old, new, 1, style).tobytes() == new.tobytes()
    middle = transition_image(old, new, 0.5, style)
    assert middle.size == old.size and middle.tobytes() not in (old.tobytes(), new.tobytes())


def test_encoder_auto_falls_back_and_explicit_unavailable_is_actionable(monkeypatch):
    monkeypatch.setattr("media.encoding.encoder_available", lambda enc: enc == "libx264")
    assert select_encoder("auto") == "libx264"
    with pytest.raises(RuntimeError, match="h264_nvenc"):
        select_encoder("h264_nvenc")


def test_settings_validate_performance_options_and_keep_webhook_secret(tmp_path, monkeypatch):
    from core import config
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "settings.json")
    settings = config.save_settings({"video_encoder": "auto", "render_workers": 2,
                                    "webhook_url": "https://example.com/private-token", "webhook_enabled": False})
    assert settings.to_public_dict()["webhook_url"] == ""
    assert settings.to_public_dict()["has_webhook_url"] is True
    assert config.save_settings({"webhook_url": ""}).webhook_url == settings.webhook_url
    for invalid in ({"render_workers": 100}, {"video_encoder": "bad"}, {"scene_transition": "bad"},
                    {"webhook_url": "http://example.com"}, {"webhook_enabled": "false"}):
        with pytest.raises(ValueError):
            config.save_settings(invalid)
    assert config.load_settings().render_workers == 2
    assert config.save_settings({"clear_webhook_url": True}).webhook_url == ""


def test_ai_prompt_and_script_support_discovered_default_mascot(tmp_path, monkeypatch):
    from ai.brain import _write_system
    from core.checks import validate_script
    folder = tmp_path / "robot"
    folder.mkdir()
    Image.new("RGBA", (80, 80), "red").save(folder / "talk_normal.png")
    monkeypatch.setattr(mascots, "ROOT", tmp_path)
    mascots.pose_paths.cache_clear()
    try:
        settings = Settings(render_mode="cream", default_mascot="robot")
        assert '"mascot": "robot"' in _write_system(settings)
        cfg = {"scenes": [{"voice_text": "Robot đang nói."}]}
        assert validate_script(cfg, settings, strict_scene_count=False, strict_duration=False) == []
        assert cfg["scenes"][0]["mascot"] == "robot"
    finally:
        mascots.pose_paths.cache_clear()


def test_export_sync_and_disabled_webhook_never_sends(tmp_path, monkeypatch):
    from core import publishing
    job = tmp_path / "job"
    job.mkdir()
    (job / "final.mp4").write_bytes(b"video")
    (job / "caption.txt").write_text("caption", encoding="utf-8")
    metadata = publishing.write_metadata(job, default_manual_script("Robot"))
    settings = Settings(export_sync_dir=str(tmp_path / "drive"))
    monkeypatch.setattr(publishing, "urlopen", lambda *a, **kw: pytest.fail("Disabled webhook sent a request"))
    report = deliver_export(job, settings, metadata)
    assert report == {"sync": "done", "webhook": "disabled", "errors": []}
    assert (tmp_path / "drive" / "job.mp4").read_bytes() == b"video"
    assert json.loads((tmp_path / "drive" / "job.metadata.json").read_text(encoding="utf-8"))["titles"] == metadata["titles"]


def test_webhook_payload_and_failure_preserve_video(tmp_path, monkeypatch):
    from core import publishing
    (tmp_path / "final.mp4").write_bytes(b"video")
    settings = Settings(webhook_enabled=True, webhook_url="https://example.com/private-token", public_base_url="https://studio.example.com")
    seen = []
    class Reply:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setattr(publishing, "urlopen", lambda req, **kw: (seen.append(req), Reply())[1])
    metadata = publishing_metadata(default_manual_script("Robot"))
    assert deliver_export(tmp_path, settings, metadata)["webhook"] == "done"
    payload = json.loads(seen[0].data)
    assert payload["event"] == "video.rendered" and "download=1" in payload["download_url"]
    settings.webhook_kind = "discord"
    deliver_export(tmp_path, settings, metadata)
    assert json.loads(seen[1].data)["allowed_mentions"] == {"parse": []}
    assert "wait=true" in seen[1].full_url
    monkeypatch.setattr(publishing, "urlopen", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("private-token")))
    report = deliver_export(tmp_path, settings, metadata)
    assert report["webhook"] == "error" and "private-token" not in json.dumps(report)
    assert (tmp_path / "final.mp4").read_bytes() == b"video"


def test_metadata_api_uses_unsaved_script_and_export_download(studio_client, monkeypatch):
    client, settings = studio_client
    created = client.post("/api/jobs", json={"mode": "manual", "idea": "Robot"}).json()
    slug, cfg = created["slug"], created["job"]["script"]
    meta = {"titles": ["A", "B", "C"], "description": "SEO Robot", "hashtags": ["robot", "#robot"]}
    monkeypatch.setattr("ai.brain.generate_publishing", lambda cfg, settings: meta)
    response = client.post(f"/api/jobs/{slug}/metadata", json={"script": cfg})
    assert response.status_code == 200
    cfg["publishing"] = response.json()["metadata"]
    assert cfg["publishing"]["hashtags"] == ["#robot"]
    (settings.jobs_path / slug / "final.mp4").write_bytes(b"already rendered")
    assert client.put(f"/api/jobs/{slug}/script", json={"script": cfg}).status_code == 200
    assert client.get(f"/api/jobs/{slug}/metadata").json()["titles"] == ["A", "B", "C"]
    assert json.loads((settings.output_path / f"{slug}.metadata.json").read_text(encoding="utf-8"))["titles"] == ["A", "B", "C"]


def test_parallel_frames_match_serial_frame_order(tmp_path):
    options = dict(mode="cream", scenes=[{"duration": 0.2, "voice_text": "Kiểm tra", "mascot": "none"}],
                   work=str(tmp_path), pad=0.05)
    serial = list(ordered_frames(options, 5, 1))
    parallel = list(ordered_frames(options, 5, 2))
    assert len(parallel) == 5 and parallel == serial


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg unavailable")
@pytest.mark.parametrize("encoder", ["libx264", "auto"])
def test_pipeline_real_ffmpeg_export_without_network(tmp_path, monkeypatch, encoder):
    from core import pipeline
    settings = Settings(jobs_dir=str(tmp_path / "jobs"), output_dir=str(tmp_path / "out"),
                        sfx_dir=str(tmp_path / "sfx"), music_dir=str(tmp_path / "music"),
                        export_sync_dir=str(tmp_path / "drive"), scene_transition="slide_down", video_encoder=encoder)
    cfg = {"render_mode": "cream", "title": {"text": "", "duration": 0},
           "scenes": [{"voice_text": "Một", "mascot": "none"}, {"voice_text": "Hai", "mascot": "none"}]}
    job = pipeline.create_manual_job("Smoke", cfg, settings)
    def fake_synthesize(scenes, work, settings):
        for i, scene in enumerate(scenes):
            path = Path(work) / f"speech-{i}.wav"
            with wave.open(str(path), "wb") as output:
                output.setnchannels(1); output.setsampwidth(2); output.setframerate(44100)
                output.writeframes(b"\x00\x00" * 8820)
            scene.update(duration=0.3, _audio=str(path), _words=[{"text": scene["voice_text"], "start": 0, "dur": 0.2}])
    monkeypatch.setattr(pipeline.audio, "synthesize", fake_synthesize)
    final, total = pipeline.step_render_video(cfg, job, settings)
    assert final.is_file() and final.stat().st_size > 0 and total == 0.6
    assert (settings.output_path / f"{job.name}.metadata.json").is_file()
    assert (tmp_path / "drive" / f"{job.name}.mp4").is_file()
    assert abs(pipeline.audio.probe_duration(str(final)) - 0.6) < 0.1
