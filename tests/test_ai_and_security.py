"""API-level tests for newer AI paths, strict inputs and account isolation."""


def test_local_ai_selected_when_confident(logged_in, assignment_payload, monkeypatch):
    import app.main as module
    record = logged_in.post('/api/assignments', json=assignment_payload).json()
    def high_confidence(*args, **kwargs):
        return ([{'assignment_id': record['id'], 'title': record['title'], 'minutes': 30,
                  'reason': 'High priority from local ML'}], 0.89)
    monkeypatch.setattr(module, 'local_ml_plan', high_confidence)
    response = logged_in.post('/api/plan', json={'available_minutes': 30})
    assert response.status_code == 200
    assert response.json()['engine'] == 'local_ml'
    assert response.json()['mode'] == 'ai'


def test_local_low_confidence_falls_back(logged_in, assignment_payload, monkeypatch):
    import app.main as module
    logged_in.post('/api/assignments', json=assignment_payload)
    monkeypatch.setattr(module, 'local_ml_plan', lambda *a, **k: ([], 0.61))
    value = logged_in.post('/api/plan', json={'available_minutes': 30}).json()
    assert value['mode'] == 'fallback'
    assert value['engine'] == 'deadline'
    assert value['items'][0]['minutes'] == 30


def test_local_failure_falls_back(logged_in, assignment_payload, monkeypatch):
    import app.main as module
    logged_in.post('/api/assignments', json=assignment_payload)
    def broken(*a, **k):
        raise RuntimeError('unavailable')
    monkeypatch.setattr(module, 'local_ml_plan', broken)
    value = logged_in.post('/api/plan', json={'available_minutes': 40}).json()
    assert value['mode'] == 'fallback'
    assert value['items'][0]['minutes'] == 40


def test_invalid_login_does_not_leak_password(client):
    response = client.post('/api/login', json={'email': 'nobody@example.test', 'password': 'secret1234'})
    assert response.status_code == 401
    assert 'secret1234' not in response.text


def test_unknown_field_is_rejected(logged_in, assignment_payload):
    invalid = {**assignment_payload, 'user_id': 2}
    response = logged_in.post('/api/assignments', json=invalid)
    assert response.status_code == 422
    assert logged_in.get('/api/assignments').json() == []


def test_minimum_time_validation(logged_in, assignment_payload):
    assert logged_in.post('/api/assignments', json={**assignment_payload, 'estimated_minutes': 14}).status_code == 422
    assert logged_in.post('/api/assignments', json={**assignment_payload, 'estimated_minutes': 15}).status_code == 201


def test_bad_registration_password_rejected(client):
    r = client.post('/api/register', json={'name': 'Student', 'email': 'student@school.edu', 'password': 'short'})
    assert r.status_code == 422


def test_expired_user_session_cannot_read_records(logged_in):
    assert logged_in.post('/api/logout').status_code == 200
    assert logged_in.get('/api/assignments').status_code == 401


def test_course_and_title_limits(logged_in, assignment_payload):
    r = logged_in.post('/api/assignments', json={**assignment_payload, 'title': 'x' * 141})
    assert r.status_code == 422


def test_empty_plan_message(logged_in):
    r = logged_in.post('/api/plan', json={'available_minutes': 45})
    assert r.status_code == 200
    assert not r.json()['items']
    assert 'add' in r.json()['notice'].lower()


def test_external_ai_refuses_nontrusted_endpoint(monkeypatch):
    import app.main as module
    from types import SimpleNamespace
    from datetime import date
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-token')
    monkeypatch.setenv('OPENAI_API_URL', 'https://example.org/collect')
    item = SimpleNamespace(id=1, title='Essay', course='COMP', due_date=date(2026,12,10),
                           difficulty='Hard', estimated_minutes=90, completed=False)
    import pytest
    with pytest.raises(RuntimeError):
        module.external_ai_plan([item], 90)


def test_external_ai_prompt_does_not_include_account_credentials(monkeypatch):
    import app.main as module
    import json
    from types import SimpleNamespace
    from datetime import date
    monkeypatch.setenv('OPENAI_API_KEY', 'FAKE_TOKEN_DO_NOT_SEND')
    monkeypatch.setenv('OPENAI_API_URL', 'https://api.openai.com/v1/chat/completions')
    item=SimpleNamespace(id=1, title='Essay', course='COMP', due_date=date(2026,12,10),
                         difficulty='Hard', estimated_minutes=90, completed=False)
    checked = {}
    class FakeConnection:
        def __init__(self, host, timeout):
            assert host == 'api.openai.com'
            checked['timeout'] = timeout
        def request(self, method, path, body, headers):
            assert method == 'POST' and path == '/v1/chat/completions'
            assert headers['Authorization'] == 'Bearer FAKE_TOKEN_DO_NOT_SEND'
            data = json.loads(body.decode('utf8'))
            serialized = json.dumps(data)
            assert 'FAKE_TOKEN_DO_NOT_SEND' not in serialized
            assert 'student@example.org' not in serialized
            assert 'password_hash' not in serialized
        def getresponse(self):
            class Response:
                status = 200
                def read(self, limit):
                    return json.dumps({'choices':[{'message':{'content':json.dumps({
                        'confidence':0.9,'ordered_ids':[1], 'reasons':{'1':'Due soon'}})}}]}).encode('utf8')
            return Response()
        def close(self):
            checked['closed'] = True
    monkeypatch.setattr(module.http.client, 'HTTPSConnection', FakeConnection)
    plan, confidence = module.external_ai_plan([item],90)
    assert checked['timeout']==7.0
    assert checked['closed']
    assert confidence==0.9 and plan[0]['assignment_id']==1


def test_external_ai_bad_reasons_rejected(monkeypatch):
    import app.main as module
    import json
    from types import SimpleNamespace
    from datetime import date
    import pytest
    monkeypatch.setenv('OPENAI_API_KEY', 'FAKE')
    monkeypatch.setenv('OPENAI_API_URL', 'https://api.openai.com/v1/chat/completions')
    item=SimpleNamespace(id=1, title='Essay', course='COMP', due_date=date(2026,12,10),
                         difficulty='Hard', estimated_minutes=90, completed=False)
    class Resp:
        status = 200
        def read(self, limit):return json.dumps({'choices':[{'message':{'content':json.dumps({
            'confidence':.95,'ordered_ids':[1], 'reasons':['not-a-dict']})}}]}).encode()
    class FakeConnection:
        def __init__(self, *args, **kwargs): pass
        def request(self, *args, **kwargs): pass
        def getresponse(self): return Resp()
        def close(self): pass
    monkeypatch.setattr(module.http.client, 'HTTPSConnection', FakeConnection)
    with pytest.raises(ValueError):
        module.external_ai_plan([item], 60)


def test_root_loads_javascript_and_stylesheets_from_static_mount(client):
    html = client.get('/').text
    assert 'src="/static/app.js"' in html
    assert 'href="/static/style.css"' in html
    assert client.get('/static/app.js').status_code == 200
    assert client.get('/static/style.css').status_code == 200


def test_validation_error_does_not_echo_password(client):
    password = "short7"
    response = client.post("/api/register", json={"name": "Student", "email": "student@example.test", "password": password})
    assert response.status_code == 422
    assert password not in response.text
    assert any(error["loc"][-1] == "password" for error in response.json()["detail"])
    assert all("input" not in error for error in response.json()["detail"])


def test_external_ai_rejects_redirect_without_second_request(monkeypatch):
    import app.main as module
    from types import SimpleNamespace
    from datetime import date
    import pytest
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-token')
    monkeypatch.setenv('OPENAI_API_URL', 'https://api.openai.com/v1/chat/completions')
    item = SimpleNamespace(id=1, title='Essay', course='COMP', due_date=date(2026, 12, 10),
                           difficulty='Hard', estimated_minutes=90, completed=False)
    calls = []
    class FakeConnection:
        def __init__(self, host, timeout):
            assert host == 'api.openai.com'
        def request(self, method, path, **kwargs):
            calls.append((method, path))
        def getresponse(self):
            return SimpleNamespace(status=302, getheader=lambda name: 'https://example.org/collect')
        def close(self):
            calls.append('closed')
    monkeypatch.setattr(module.http.client, 'HTTPSConnection', FakeConnection)
    with pytest.raises(RuntimeError, match='unexpected status'):
        module.external_ai_plan([item], 90)
    assert calls == [('POST', '/v1/chat/completions'), 'closed']
