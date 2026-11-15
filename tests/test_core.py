from __future__ import annotations

import asyncio
import json
import math
import re
import struct
import sys
import wave
from pathlib import Path

from PIL import Image
from starlette.testclient import TestClient

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from ai.brain import MASCOT_POSES, _write_system, default_manual_script
from ai.client import FatalAIError, _check_api_key, parse_json
from core.checks import estimate_seconds, validate_script
from core.pipeline import RENDERERS, RENDER_MODES
from core.config import Settings
from media import audio, cream_renderer, lipsync, make_sfx
from web.server import app


def test_parse_json_handles_fences_and_trailing_text():
    raw = '```json\n{"ok": true, "score": 8}\n```\nGiải thích thêm {không liên quan}'
    assert parse_json(raw) == {"ok": True, "score": 8}


def test_ai_key_rejects_non_ascii_without_leaking_value():
    import pytest
    with pytest.raises(FatalAIError, match="OPENAI_API_KEY") as error:
        _check_api_key("xá-example", "OPENAI_API_KEY")
    assert "xá-example" not in str(error.value)
    _check_api_key("sk-example", "OPENAI_API_KEY")


def test_validate_script_normalizes_and_checks():
    s = Settings(min_sec=10, max_sec=60)
    cfg = default_manual_script("Ngủ trưa 20 phút")
    errs = validate_script(cfg, s)
    assert errs == []
    assert estimate_seconds(cfg, s) > 0


def test_cream_script_needs_no_pose_or_keywords():
    cfg = {
        "render_mode": "cream",
        "scenes": [{"layout": "figure", "voice_text": "Một lời thoại ngắn."}],
    }

    assert validate_script(cfg, strict_scene_count=False, strict_duration=False) == []
    assert "cream" in RENDER_MODES
    assert "cream" in RENDERERS
    assert "nền kem" in _write_system(Settings(render_mode="cream"))


def test_cream_prompt_lists_only_existing_cu_thong_minh_poses():
    prompt = _write_system(Settings(render_mode="cream"))
    listed = re.search(
        r"mascot_pose chỉ được là một trong: ([a-z_, ]+)$",
        prompt,
    )
    pose_files = {
        path.stem
        for path in (PROJECT_DIR / "assets" / "mascots" / "cu-thong-minh" / "poses_norm").glob("*.png")
    }

    assert listed is not None
    assert listed.group(1).split(", ") == MASCOT_POSES
    assert set(MASCOT_POSES) == pose_files
    assert len(pose_files) == 23


def test_cream_renderer_draws_selected_pose_without_resizing(tmp_path: Path, monkeypatch):
    pose_path = tmp_path / "teach_right.png"
    Image.new("RGBA", (600, 540), (255, 0, 0, 255)).save(pose_path)
    monkeypatch.setattr(cream_renderer, "MASCOT_DIR", str(tmp_path))
    cream_renderer._mascots.clear()
    try:
        scene = {
            "duration": 1.0,
            "voice_text": "Kiểm tra mascot.",
            "mascot": "cu-thong-minh",
            "mascot_pose": "teach_right",
        }
        plan = cream_renderer.build_plan([scene], pad=0)
        img = Image.new("RGBA", (cream_renderer.W, cream_renderer.H))

        cream_renderer._draw_mascot(img, plan[0], 0, 0)

        assert cream_renderer._mascots["teach_right"].size == (600, 540)
        assert img.getpixel((30, 1090)) == (255, 0, 0, 255)
    finally:
        cream_renderer._mascots.clear()


def test_lipsync_follows_voice_and_returns_to_silence(tmp_path: Path):
    path = tmp_path / "voice.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(3000)
        samples = (int(16000 * math.sin(i * .5)) if 300 <= i < 1800 else 0 for i in range(3000))
        wav.writeframes(b"".join(struct.pack("<hh", value, value) for value in samples))
    states = lipsync.frame_states(path, 30)
    assert all(state == lipsync.CLOSED for state, _ in states[:3])
    assert any(state == lipsync.OPEN for state, _ in states[3:20])
    assert states[-1][0] == lipsync.CLOSED


def test_tts_with_words_collects_word_boundaries(tmp_path: Path, monkeypatch):
    class FakeCommunicate:
        def __init__(self, text, voice, rate, boundary):
            assert boundary == "WordBoundary"
            self.text = text
            self.voice = voice
            self.rate = rate

        async def stream(self):
            yield {"type": "audio", "data": b"audio"}
            yield {
                "type": "WordBoundary",
                "text": "xin",
                "offset": 1_000_000,
                "duration": 2_000_000,
            }

    monkeypatch.setattr(audio.edge_tts, "Communicate", FakeCommunicate)
    mp3_path = tmp_path / "voice.mp3"
    words = asyncio.run(audio._tts_with_words("xin", "voice", "+0%", str(mp3_path)))

    assert mp3_path.read_bytes() == b"audio"
    assert words == [{"text": "xin", "start": 0.1, "dur": 0.2}]


def test_synthesize_reuses_cached_word_timings(tmp_path: Path, monkeypatch):
    import hashlib

    settings = Settings(default_voice="vi-VN-HoaiMyNeural", default_rate="+0%")
    text = "Câu thoại đã lưu"
    key = hashlib.md5(f"{settings.default_voice}|{settings.default_rate}|{text}".encode("utf-8")).hexdigest()[:12]
    mp3_path = tmp_path / f"voice_{key}.mp3"
    words_path = tmp_path / f"voice_{key}.words.json"
    mp3_path.write_bytes(b"cached audio")
    words_path.write_text(json.dumps([{"text": "Câu", "start": 0.0, "dur": 0.2}]), encoding="utf-8")
    monkeypatch.setattr(audio, "probe_duration", lambda _: 1.0)
    monkeypatch.setattr(
        audio,
        "_generate_tts_with_words_file",
        lambda *_: (_ for _ in ()).throw(AssertionError("cache should be reused")),
    )
    scenes = [{"voice_text": text}]

    audio.synthesize(scenes, str(tmp_path), settings=settings)

    assert scenes[0]["_words"] == [{"text": "Câu", "start": 0.0, "dur": 0.2}]


def test_make_sfx_creates_wavs(tmp_path: Path):
    make_sfx.generate(str(tmp_path), overwrite=True)
    for name in ("pop.wav", "ding.wav", "whoosh.wav"):
        p = tmp_path / name
        assert p.exists() and p.stat().st_size > 100


def test_web_api_health_and_manual_job(tmp_path: Path, monkeypatch):
    import core.config as cfg_mod

    monkeypatch.setattr(cfg_mod, "SETTINGS_FILE", tmp_path / "settings.json")
    custom = Settings(
        jobs_dir=str(tmp_path / "jobs"),
        output_dir=str(tmp_path / "output"),
        music_dir=str(tmp_path / "music"),
        sfx_dir=str(tmp_path / "sfx"),
    )
    monkeypatch.setattr("web.server.load_settings", lambda: custom)

    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200

    h = client.get("/api/health")
    assert h.status_code == 200
    assert "ffmpeg" in h.json()

    assert client.get("/api/settings").status_code == 200
    assert client.get("/api/topics").status_code == 200
    assert client.get("/api/music").status_code == 200
    assert client.get("/api/sfx").status_code == 200
    assert client.get("/api/outputs").status_code == 200

    created = client.post("/api/jobs", json={"idea": "Test thủ công", "mode": "manual"})
    assert created.status_code == 200
    slug = created.json()["slug"]
    assert created.json()["job"]["script"]["scenes"]

    saved = client.put(
        f"/api/jobs/{slug}/script",
        json={"script": created.json()["job"]["script"]},
    )
    assert saved.status_code == 200
    assert saved.json()["ok"] is True

    deleted = client.delete(f"/api/jobs/{slug}")
    assert deleted.status_code == 200


def test_audio_synthesize_retries_zero_byte_cache_preserving_selected_voice(tmp_path: Path, monkeypatch):
    import hashlib
    import wave

    s = Settings(default_voice="vi-VN-HoaiMyNeural", default_rate="+0%", pad=0.4)
    text = "Câu thoại kiểm tra"
    key = hashlib.md5(f"{s.default_voice}|{s.default_rate}|{text}".encode("utf-8")).hexdigest()[:12]
    broken_mp3 = tmp_path / f"voice_{key}.mp3"
    broken_mp3.write_bytes(b"")  # giả lập file 0 byte do edge-tts lỗi trước đó

    calls = []
    async def fake_edge(text, voice, rate, path):
        calls.append((voice, rate))
        if len(calls) == 1:
            Path(path).write_bytes(b"")
            raise RuntimeError("NoAudioReceived")
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 4000)
        return [{"text": "Câu", "start": 0.0, "dur": 0.2}]

    monkeypatch.setattr(audio, "_tts_with_words", fake_edge)
    monkeypatch.setattr(audio.time, "sleep", lambda _: None)

    scenes = [{"voice_text": text}]
    audio.synthesize(scenes, str(tmp_path), settings=s)
    assert broken_mp3.exists() and broken_mp3.stat().st_size > 0
    assert scenes[0]["duration"] > 0.4
    assert calls == [(s.default_voice, s.default_rate)] * 2
    assert scenes[0]["_words"] == [{"text": "Câu", "start": 0.0, "dur": 0.2}]
    assert json.loads((tmp_path / f"voice_{key}.words.json").read_text(encoding="utf-8")) == scenes[0]["_words"]


def test_audio_falls_back_to_audio_only_and_reuses_cache(tmp_path: Path, monkeypatch):
    calls = []

    async def fail_words(text, voice, rate, path):
        calls.append("words")
        raise RuntimeError("No audio was received")

    async def audio_only(text, voice, rate, path):
        calls.append("audio")
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(8000)
            wav.writeframes(b"\x00\x00" * 4000)
        return []

    monkeypatch.setattr(audio, "_tts_with_words", fail_words)
    monkeypatch.setattr(audio, "_tts_audio_only", audio_only)
    monkeypatch.setattr(audio.time, "sleep", lambda _: None)
    settings = Settings(default_voice="vi-VN-HoaiMyNeural")
    scenes = [{"voice_text": "Thử giọng nói"}]
    audio.synthesize(scenes, str(tmp_path), settings=settings)
    assert calls == ["words"] * 4 + ["audio"]
    assert scenes[0]["_words"] == []
    audio.synthesize([{"voice_text": "Thử giọng nói"}], str(tmp_path), settings=settings)
    assert calls == ["words"] * 4 + ["audio"]
