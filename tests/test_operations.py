from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import io
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
import wave

import pytest
from starlette.testclient import TestClient

from core import config, pipeline
from core.file_lock import process_lock, LockBusyError
from core.file_lock import process_running
from web.server import app


def test_lock_is_released_after_process_crash(tmp_path):
    lock = tmp_path / 'lock'
    script = 'from core.file_lock import process_lock; import sys,time;\nwith process_lock(sys.argv[1]):\n print("ready",flush=True); time.sleep(60)'
    process = subprocess.Popen([sys.executable, '-c', script, str(lock)], stdout=subprocess.PIPE)
    try:
        assert process.stdout.readline().strip() == b'ready'
        assert process_running(process.pid)
        with pytest.raises(LockBusyError):
            with process_lock(lock, timeout=.1):
                pass
    finally:
        process.kill()
        process.wait(timeout=10)
        process.stdout.close()
    assert not process_running(process.pid)
    with process_lock(lock, timeout=.1):
        pass


def test_parallel_job_creation_does_not_overwrite(tmp_path):
    settings = replace(config.Settings(), jobs_dir=str(tmp_path))
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = list(pool.map(lambda _: pipeline.new_job('same idea', settings), range(20)))
    assert len(set(jobs)) == 20
    assert all((job / 'idea.txt').read_text() == 'same idea' for job in jobs)


@pytest.mark.parametrize('updates', [{'music_dir': []}, {'render_workers': True}, {'max_attempts': 0}, {'bgm_vol': 2}, {'default_rate': 'fast'}, {'min_sec': 60,'max_sec':30}])
def test_invalid_settings_preserve_file(tmp_path, monkeypatch, updates):
    path = tmp_path / 'settings.json'
    path.write_text('{}')
    monkeypatch.setattr(config, 'SETTINGS_FILE', path)
    with pytest.raises((ValueError, TypeError)):
        config.save_settings(updates)
    assert path.read_text() == '{}'


def test_invalid_music_does_not_overwrite_library(tmp_path):
    target = tmp_path / 'same.wav'
    target.write_bytes(b'previous audio')
    settings = replace(config.Settings(), music_dir=str(tmp_path))
    with patch('web.server.load_settings', return_value=settings), patch('core.recovery.recover_interrupted'), TestClient(app) as client:
        response = client.post('/api/music/upload', files={'file':('same.wav',b'invalid audio','audio/wav')})
        assert response.status_code == 400
        assert target.read_bytes() == b'previous audio'
        assert list(tmp_path.iterdir()) == [target]


def test_valid_music_uploaded_and_retrieved(tmp_path):
    data = io.BytesIO()
    with wave.open(data,'wb') as stream:
        stream.setnchannels(1); stream.setsampwidth(2); stream.setframerate(22050)
        stream.writeframes(b'\0\0' * 2205)
    settings = replace(config.Settings(), music_dir=str(tmp_path))
    with patch('web.server.load_settings', return_value=settings), patch('core.recovery.recover_interrupted'), TestClient(app) as client:
        response = client.post('/api/music/upload', files={'file':('sample.wav',data.getvalue(),'audio/wav')})
        assert response.status_code == 200
        assert client.get('/api/music/sample.wav').content == data.getvalue()


def test_upload_size_checked_before_reading():
    with patch('core.recovery.recover_interrupted'), TestClient(app) as client:
        response = client.post('/api/music/upload', content=b'', headers={'content-length':str(102 * 1024 * 1024)})
        assert response.status_code == 413


@pytest.mark.parametrize('contents', ['[]', '{', '{"pad": NaN}', '{"default_voice": []}'])
def test_corrupt_settings_are_never_overwritten(tmp_path, monkeypatch, contents):
    path = tmp_path / 'settings.json'
    path.write_text(contents)
    monkeypatch.setattr(config,'SETTINGS_FILE',path)
    with pytest.raises(ValueError):
        config.save_settings({'pad': .3})
    assert path.read_text() == contents


def test_vietnamese_log_survives_legacy_windows_console(tmp_path, monkeypatch):
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding='cp1252')
    monkeypatch.setattr(sys, 'stdout', stream)
    pipeline.log(tmp_path, 'Tạo giọng nói')
    assert 'Tạo giọng nói' in (tmp_path / 'log.txt').read_text(encoding='utf-8')
