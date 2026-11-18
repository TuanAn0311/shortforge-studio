from dataclasses import replace
import json

import httpx
import pytest
from ai import client
from core.config import Settings


def setup_provider(monkeypatch, handler):
    original = client.openai.OpenAI
    monkeypatch.setattr(client.openai,'OpenAI', lambda **kwargs: original(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(handler))))
    return replace(Settings(),ai_provider='openai_compatible',openai_api_key='local-test-secret',openai_base_url='http://localhost/v1')


def test_real_sdk_roundtrip_to_mock_http(monkeypatch):
    def respond(request):
        assert json.loads(request.content)['model'] == 'test-model'
        return httpx.Response(200,json={'id':'test','object':'chat.completion','created':0,'model':'test-model',
            'choices':[{'index':0,'message':{'role':'assistant','content':'{"ok":true}'},'finish_reason':'stop'}]})
    settings = setup_provider(monkeypatch,respond)
    assert client.ask_json('system','user','test-model',settings=settings) == {'ok':True}


@pytest.mark.parametrize('env_value', ['', '   '])
def test_empty_base_url_uses_real_default_despite_blank_environment(monkeypatch, env_value):
    def respond(request):
        assert request.url.scheme == 'https'
        assert request.url.host == 'api.openai.com'
        return httpx.Response(200,json={'id':'test','object':'chat.completion','created':0,'model':'test-model',
            'choices':[{'index':0,'message':{'role':'assistant','content':'{"ok":true}'},'finish_reason':'stop'}]})
    settings = setup_provider(monkeypatch,respond)
    monkeypatch.setenv('OPENAI_BASE_URL',env_value)
    settings = replace(settings,openai_base_url='')
    assert client.ask_json('system','user','test-model',settings=settings,retries=1) == {'ok':True}


def test_authentication_error_never_echoes_key(monkeypatch):
    settings = setup_provider(monkeypatch,lambda request:httpx.Response(401,json={'error':{'message':'Bad key: local-test-secret','type':'invalid_request_error'}}))
    with pytest.raises(client.FatalAIError) as error:
        client.ask_json('system','user','test-model',settings=settings)
    assert 'local-test-secret' not in str(error.value)
    assert '401' in str(error.value)


def test_transient_errors_have_bounded_retries(monkeypatch):
    calls, sleeps = [], []
    def respond(request):
        calls.append(True)
        return httpx.Response(503,json={'error':{'message':'secret URL should not be logged','type':'server_error'}})
    settings = setup_provider(monkeypatch,respond)
    monkeypatch.setattr(client.time,'sleep',sleeps.append)
    with pytest.raises(RuntimeError) as error:
        client.ask_json('system','user','test-model',settings=settings,retries=3)
    assert len(calls) == 3
    assert len(sleeps) == 2
    assert 'secret URL' not in str(error.value)


@pytest.mark.parametrize('text',['{"x":NaN}','{"x":Infinity}','{"x":-Infinity}'])
def test_nonfinite_ai_numbers_rejected(text):
    with pytest.raises(ValueError):
        client.parse_json(text)


@pytest.mark.parametrize('field', ['code','type'])
def test_exhausted_quota_is_not_retried_or_leaked(monkeypatch, field):
    calls = []
    def respond(request):
        calls.append(True)
        return httpx.Response(429,json={'error':{'message':'local-test-secret',field:'insufficient_quota'}})
    settings = setup_provider(monkeypatch,respond)
    with pytest.raises(client.FatalAIError) as error:
        client.ask_json('system','user','model',settings=settings,retries=3)
    assert len(calls) == 1
    assert 'quota' in str(error.value)
    assert 'local-test-secret' not in str(error.value)


def test_connection_diagnosis_uses_types_without_sensitive_messages():
    import ssl
    cause = ssl.SSLCertVerificationError('secret URL and API key')
    failure = client.openai.APIConnectionError(request=httpx.Request('POST','https://example.com'))
    failure.__cause__ = cause
    message = client._provider_error('AI',failure)
    assert 'TLS' in message
    assert 'secret URL' not in message
