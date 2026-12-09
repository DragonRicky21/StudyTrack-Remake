"""Integration tests: success cases, bad input, authorization, durable data, and fallback."""


def test_health_checks_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_authentication_required(client):
    assert client.get("/api/assignments").status_code == 401
    assert client.post("/api/assignments", json={}).status_code == 401


def test_register_login_logout(client):
    values = {"name": "Rafael", "email": "rafael@example.com", "password": "very-long-password"}
    assert client.post("/api/register", json=values).status_code == 201
    assert client.get("/api/me").json()["email"] == "rafael@example.com"
    assert client.post("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/login", json={"email": values["email"], "password": "wrong"}).status_code == 401
    assert client.post("/api/login", json={"email": values["email"], "password": values["password"]}).status_code == 200
    assert client.post("/api/register", json=values).status_code == 409


def test_full_assignment_journey(logged_in, assignment_payload):
    c = logged_in
    created = c.post("/api/assignments", json=assignment_payload)
    assert created.status_code == 201
    ident = created.json()["id"]
    assert c.get("/api/assignments").json()[0]["title"] == "Requirements review"
    edit = {**assignment_payload, "title": "Updated title", "estimated_minutes": 180}
    assert c.put(f"/api/assignments/{ident}", json=edit).json()["title"] == "Updated title"
    completed = c.patch(f"/api/assignments/{ident}/completion", json={"completed": True})
    assert completed.status_code == 200 and completed.json()["completed"] is True
    assert c.patch(f"/api/assignments/{ident}/completion", json={"completed": False}).json()["completed"] is False
    assert c.get("/api/assignments").json()[0]["estimated_minutes"] == 180
    assert c.delete(f"/api/assignments/{ident}").json() == {"deleted": True}
    assert c.get("/api/assignments").json() == []


def test_invalid_assignment_is_rejected_without_data_loss(logged_in, assignment_payload):
    c = logged_in
    created = c.post("/api/assignments", json=assignment_payload).json()
    ident = created["id"]
    invalid = {**assignment_payload, "course": "", "estimated_minutes": -4}
    r = c.put(f"/api/assignments/{ident}", json=invalid)
    assert r.status_code == 422
    saved = c.get("/api/assignments").json()
    assert len(saved) == 1
    assert saved[0]["course"] == assignment_payload["course"]
    assert saved[0]["estimated_minutes"] == 120


def test_accounts_cannot_access_each_others_assignments(client, assignment_payload):
    c = client
    assert c.post("/api/register", json={"name": "A", "email": "a@example.com", "password": "12345678"}).status_code == 201
    ident = c.post("/api/assignments", json=assignment_payload).json()["id"]
    c.post("/api/logout")
    assert c.post("/api/register", json={"name": "B", "email": "b@example.com", "password": "12345678"}).status_code == 201
    assert c.get("/api/assignments").json() == []
    assert c.put(f"/api/assignments/{ident}", json=assignment_payload).status_code == 404
    assert c.delete(f"/api/assignments/{ident}").status_code == 404
    assert c.patch(f"/api/assignments/{ident}/completion", json={"completed": True}).status_code == 404


def test_plan_works_without_external_ai(logged_in, assignment_payload):
    c = logged_in
    c.post("/api/assignments", json=assignment_payload)
    r = c.post("/api/plan", json={"available_minutes": 90, "allow_external_ai": False})
    assert r.status_code == 200
    assert r.json()["mode"] in {"ai", "fallback"}
    assert r.json()["engine"] in {"local_ml", "deadline"}
    assert len(r.json()["items"]) == 1
    assert r.json()["items"][0]["minutes"] == 90


def test_ai_unconfigured_falls_back_safely(logged_in, assignment_payload, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    c = logged_in
    c.post("/api/assignments", json=assignment_payload)
    r = c.post("/api/plan", json={"available_minutes": 30, "allow_external_ai": True})
    assert r.status_code == 200
    assert r.json()["mode"] == "fallback"
    assert "unavailable" in r.json()["notice"].lower()
    assert len(c.get("/api/assignments").json()) == 1


def test_bad_planner_duration_rejected(logged_in):
    assert logged_in.post("/api/plan", json={"available_minutes": 0}).status_code == 422


def test_persistence_across_app_recreation(tmp_path, assignment_payload):
    from fastapi.testclient import TestClient
    from app.main import create_app

    db_url = "sqlite:///" + str(tmp_path / "restart.db")
    with TestClient(create_app(database_url=db_url, secret_key="test-secret")) as first:
        assert first.post("/api/register", json={"name":"Casey","email":"casey@example.org","password":"password123"}).status_code == 201
        assert first.post("/api/assignments", json=assignment_payload).status_code == 201
    with TestClient(create_app(database_url=db_url, secret_key="test-secret")) as second:
        assert second.post("/api/login", json={"email":"casey@example.org","password":"password123"}).status_code == 200
        entries = second.get("/api/assignments").json()
        assert len(entries) == 1
        assert entries[0]["title"] == "Requirements review"


def test_low_confidence_ai_forces_fallback(logged_in, assignment_payload, monkeypatch):
    import app.main as module
    client = logged_in
    client.post("/api/assignments", json=assignment_payload)
    def low_confidence(*args, **kwargs):
        return ([{"assignment_id":999,"title":"Bad suggestion","minutes":30,"reason":""}], 0.45)
    monkeypatch.setattr(module, "external_ai_plan", low_confidence)
    result = client.post("/api/plan", json={"available_minutes":30,"allow_external_ai":True}).json()
    assert result["mode"] == "fallback"
    assert result["confidence"] == 0.45
    assert result["items"][0]["title"] == assignment_payload["title"]


def test_high_confidence_ai_response_can_be_shown(logged_in, assignment_payload, monkeypatch):
    import app.main as module
    client = logged_in
    created = client.post("/api/assignments", json=assignment_payload).json()
    def high_confidence(*args, **kwargs):
        return ([{"assignment_id": created["id"], "title": created["title"],
                  "minutes":30, "reason":"Due soon"}], 0.83)
    monkeypatch.setattr(module,"external_ai_plan",high_confidence)
    result = client.post("/api/plan", json={"available_minutes":30,"allow_external_ai":True}).json()
    assert result["mode"] == "ai"
    assert result["confidence"] == 0.83
    assert result["items"][0]["reason"] == "Due soon"


def test_revision_endpoint(client, monkeypatch):
    monkeypatch.setenv("STUDYTRACK_REVISION", "revision-test-sha")
    assert client.get("/version").json() == {"revision": "revision-test-sha"}
