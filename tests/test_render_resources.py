import json
import shutil
import subprocess
import threading
import hashlib
from concurrent.futures import ThreadPoolExecutor

import pytest

from core import pipeline
from media.frame_writer import write_rgb_video
from media.video_writer import write_silent_video


@pytest.fixture
def ffmpeg():
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        pytest.skip('FFmpeg and FFprobe required')


def test_real_ffmpeg_silent_video_has_both_streams(tmp_path, ffmpeg):
    path = tmp_path / 'video.mp4'
    frame = bytes([80, 100, 120]) * (64 * 96)
    write_silent_video(iter([frame] * 3), path, .3, width=64, height=96, fps=10)
    probe = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(path)],
                           capture_output=True, check=True, timeout=10)
    streams = json.loads(probe.stdout)['streams']
    assert {s['codec_type'] for s in streams} == {'audio', 'video'}
    assert next(s for s in streams if s['codec_type'] == 'video')['codec_name'] == 'h264'
    assert next(s for s in streams if s['codec_type'] == 'audio')['channels'] == 2
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize('failure', ['frame', 'encoder', 'callback'])
def test_failed_render_keeps_previous_file_and_closes_source(tmp_path, ffmpeg, failure):
    target = tmp_path / 'video.mp4'
    target.write_bytes(b'previous completed video')
    closed = []
    def frames():
        try:
            yield bytes(64 * 96 * 3)
            if failure == 'frame':
                raise ValueError('composition failed')
            yield bytes(64 * 96 * 3)
        finally:
            closed.append(True)
    def progress(*args):
        if failure == 'callback':
            raise ValueError('callback failed')
    with pytest.raises((ValueError, RuntimeError, BrokenPipeError)):
        write_rgb_video(frames(), target, width=64, height=96, fps=10,
                        encoding=['-c:v', 'invalid_encoder' if failure == 'encoder' else 'libx264'],
                        on_progress=progress)
    assert closed
    assert target.read_bytes() == b'previous completed video'
    assert list(tmp_path.iterdir()) == [target]


def test_render_slot_serializes_jobs_and_releases_after_error(monkeypatch):
    entered = threading.Event()
    release = threading.Event()
    waiting = threading.Event()
    calls = []
    def render(cfg, *args):
        calls.append(cfg)
        if cfg == 'first':
            entered.set()
            assert release.wait(5)
            raise ValueError('failed first job')
        return 'success'
    monkeypatch.setattr(pipeline, '_step_render_video', render)
    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(pipeline.step_render_video, 'first', 'job')
        assert entered.wait(5)
        second = pool.submit(pipeline.step_render_video, 'second', 'job', on_progress=lambda *args: waiting.set())
        try:
            assert waiting.wait(5)
            assert calls == ['first']
        finally:
            release.set()
        with pytest.raises(ValueError):
            first.result(timeout=5)
        assert second.result(timeout=5) == 'success'


def test_cream_render_and_parallel_frame_order(tmp_path, ffmpeg):
    from media.render_engine import render_video, ordered_frames
    scenes = [{'layout': 'typewriter', 'text': 'Test', 'voice_text': 'Test',
               'duration': .12, 'mascot': 'none', 'sfx': False}]
    options = dict(mode='cream', scenes=scenes, pad=0, work=str(tmp_path))
    def hashes(workers):
        return [hashlib.sha256(frame).digest() for frame in ordered_frames(options, 3, workers)]
    assert hashes(1) == hashes(2)
    target = tmp_path / 'cream.mp4'
    plan = render_video('cream', scenes, target, pad=0, work=str(tmp_path))
    assert plan[-1]['end'] > 0
    result = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                             '-show_entries', 'stream=width,height', '-of', 'json', str(target)],
                            capture_output=True, check=True, timeout=10)
    assert json.loads(result.stdout)['streams'][0] == {'width':1080,'height':1920}
