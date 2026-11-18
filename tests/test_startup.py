import os
import subprocess
import sys
from unittest.mock import patch

import pytest
import run_ui


def test_production_mode_disables_reload(monkeypatch):
    monkeypatch.setenv('SHORTFORGE_PRODUCTION','0')
    monkeypatch.setenv('SHORTFORGE_LIVE_RELOAD','1')
    with patch('run_ui.uvicorn.run') as run:
        run_ui.main(['--production','--no-open'])
        assert run.call_args.kwargs['reload'] is False
        assert run.call_args.kwargs['host'] == '127.0.0.1'
        assert os.environ['SHORTFORGE_PRODUCTION'] == '1'


def test_production_mode_refuses_public_binding():
    with patch('run_ui.uvicorn.run') as run, pytest.raises(SystemExit):
        run_ui.main(['--production','--no-open','--host','0.0.0.0'])
    run.assert_not_called()


def test_production_rejects_dns_rebinding_host():
    code = '''import os
os.environ['SHORTFORGE_PRODUCTION']='1'
from web.server import app
from starlette.testclient import TestClient
client=TestClient(app)
assert client.get('/api/health',headers={'host':'evil.example'}).status_code==400
assert client.get('/api/health',headers={'host':'127.0.0.1'}).status_code==200
'''
    subprocess.run([sys.executable,'-c',code],check=True,capture_output=True,timeout=30)
