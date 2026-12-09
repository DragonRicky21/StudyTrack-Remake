"""Real PostgreSQL tests; each case owns a disposable schema, never production data."""
from __future__ import annotations

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.main import create_app


@pytest.fixture
def postgres_url():
    raw = os.getenv("TEST_POSTGRES_URL")
    if not raw:
        if os.getenv("REQUIRE_POSTGRES") == "1":
            pytest.fail("TEST_POSTGRES_URL is required for PostgreSQL CI")
        pytest.skip("Set TEST_POSTGRES_URL to an isolated PostgreSQL test database")
    url = make_url(raw)
    assert url.drivername == "postgresql+psycopg", "Use psycopg PostgreSQL, not SQLite"
    assert url.database and url.database.endswith("_test"), "Use a dedicated *_test database"
    schema = "studytrack_test_" + uuid4().hex
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            assert connection.dialect.name == "postgresql"
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        isolated = url.update_query_dict({"options": f"-csearch_path={schema}"})
        yield isolated.render_as_string(hide_password=False)
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        engine.dispose()


@pytest.fixture
def pg_client(postgres_url):
    with TestClient(create_app(database_url=postgres_url, secret_key="postgres-test-only-secret")) as client:
        yield client


def register(client, email):
    response = client.post("/api/register", json={"name": "Test Student", "email": email, "password": "test-only-Password123"})
    assert response.status_code == 201, response.text


def test_postgresql_crud(pg_client, assignment_payload):
    c = pg_client
    assert c.get("/health").json() == {"status": "ok", "database": "connected"}
    register(c, "one@example.test")
    result = c.post("/api/assignments", json=assignment_payload)
    assert result.status_code == 201
    ident = result.json()["id"]
    assert c.put(f"/api/assignments/{ident}", json={**assignment_payload, "title": "Edited"}).json()["title"] == "Edited"
    assert c.patch(f"/api/assignments/{ident}/completion", json={"completed": True}).json()["completed"] is True
    assert c.patch(f"/api/assignments/{ident}/completion", json={"completed": False}).json()["completed"] is False
    assert c.delete(f"/api/assignments/{ident}").status_code == 200
    assert c.get("/api/assignments").json() == []


def test_postgresql_ownership_and_validation(pg_client, assignment_payload):
    c = pg_client
    register(c, "owner@example.test")
    ident = c.post("/api/assignments", json=assignment_payload).json()["id"]
    assert c.put(f"/api/assignments/{ident}", json={**assignment_payload, "estimated_minutes": -1}).status_code == 422
    assert c.get("/api/assignments").json()[0]["title"] == assignment_payload["title"]
    c.post("/api/logout")
    register(c, "other@example.test")
    assert c.get("/api/assignments").json() == []
    assert c.put(f"/api/assignments/{ident}", json=assignment_payload).status_code == 404
    assert c.delete(f"/api/assignments/{ident}").status_code == 404
    assert c.patch(f"/api/assignments/{ident}/completion", json={"completed": True}).status_code == 404


def test_postgresql_persistence(postgres_url, assignment_payload):
    with TestClient(create_app(database_url=postgres_url, secret_key="postgres-test-only-secret")) as c:
        register(c, "persist@example.test")
        assert c.post("/api/assignments", json=assignment_payload).status_code == 201
    with TestClient(create_app(database_url=postgres_url, secret_key="postgres-test-only-secret")) as c:
        assert c.post("/api/login", json={"email": "persist@example.test", "password": "test-only-Password123"}).status_code == 200
        assert c.get("/api/assignments").json()[0]["title"] == assignment_payload["title"]


def test_postgresql_plan_and_duplicate_email(pg_client, assignment_payload, monkeypatch):
    c = pg_client
    register(c, "plan@example.test")
    assert c.post("/api/register", json={"name":"Duplicate", "email":"plan@example.test", "password":"test-only-Password123"}).status_code == 409
    assert c.post("/api/assignments", json=assignment_payload).status_code == 201
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = c.post("/api/plan", json={"available_minutes": 30, "allow_external_ai": True})
    assert result.status_code == 200 and result.json()["mode"] == "fallback"
    assert result.json()["items"][0]["minutes"] == 30
