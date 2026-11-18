import json
from dataclasses import replace
from unittest.mock import patch

import pytest
from starlette.testclient import TestClient

from core import config, recovery
from web.server import app


@pytest.mark.parametrize('body', ['[]', 'null', '"text"', '{', '{"pad": NaN}'])
def test_invalid_envelopes_never_write_settings(body):
    with patch('web.server.save_settings') as save:
        with patch('core.recovery.recover_interrupted'), TestClient(app) as client:
            response = client.put('/api/settings', content=body)
        assert response.status_code == 400
        save.assert_not_called()


def test_large_json_rejected_before_creating_jobs():
    with patch('web.server.new_job') as create:
        with patch('core.recovery.recover_interrupted'), TestClient(app) as client:
            result = client.post('/api/jobs', content=b'x' * (4 * 1024 * 1024 + 1))
        assert result.status_code == 413
        create.assert_not_called()


@pytest.mark.parametrize('body', [{'ideas':'accidental string'}, {'ideas':[{}]}, {'ideas':['ok'], 'mode':'unknown'}])
def test_invalid_batch_never_creates_jobs(body):
    with patch('web.server.new_job') as create:
        with patch('core.recovery.recover_interrupted'), TestClient(app) as client:
            result = client.post('/api/jobs/batch', json=body)
        assert result.status_code == 400
        create.assert_not_called()


@pytest.mark.parametrize('script', [{'title': 'wrong'}, {'render_mode': []}, {'scenes': [{'face': {}}]}])
def test_malformed_nested_script_never_creates_jobs(script):
    with patch('web.server.create_manual_job') as create:
        with patch('core.recovery.recover_interrupted'), TestClient(app) as client:
            result = client.post('/api/jobs/batch_scripts', json={'items': [script]})
        assert result.status_code == 400
        create.assert_not_called()


def test_recovery_is_idempotent_and_never_retries_remote_upload(tmp_path, monkeypatch):
    jobs = tmp_path / 'jobs'
    job = jobs / 'interrupted'
    job.mkdir(parents=True)
    state = job / 'state.json'
    state.write_text(json.dumps({'render':'rendering', 'script':'approved'}))
    queue = tmp_path / 'posts.json'
    queue.write_text(json.dumps([{'status':'submitting','fb_video_id':None}, {'status':'scheduled','fb_video_id':'123'}]))
    monkeypatch.setattr(recovery, 'load_settings', lambda: replace(config.Settings(), jobs_dir=str(jobs)))
    monkeypatch.setattr(recovery.queue, 'QUEUE', queue)
    monkeypatch.setattr(recovery.queue, 'LOCK', tmp_path / 'posts.lock')
    with patch.object(recovery.queue, 'upload_video') as upload:
        assert recovery.recover_interrupted() == {'uploads':1,'renders':1}
        assert recovery.recover_interrupted() == {'uploads':0,'renders':0}
        upload.assert_not_called()
    records = json.loads(queue.read_text())
    assert records[0]['status'] == 'needs_review'
    assert records[1] == {'status':'scheduled','fb_video_id':'123'}
    assert json.loads(state.read_text())['render'] == 'failed'
