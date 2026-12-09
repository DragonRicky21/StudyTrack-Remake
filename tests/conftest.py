"""Isolated HTTP/API test fixtures: SQLite per test, no Docker required."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path):
    database_url = "sqlite:///" + str(tmp_path / "test.db")
    application = create_app(database_url=database_url, secret_key="nonproduction-test-secret")
    with TestClient(application) as session:
        yield session


@pytest.fixture
def logged_in(client):
    response = client.post("/api/register", json={
        "name": "Sample Student", "email": "student@example.org", "password": "a-sample-password-123",
    })
    assert response.status_code == 201
    return client


@pytest.fixture
def assignment_payload():
    return {"course": "COMP 425", "title": "Requirements review", "due_date": "2026-12-02",
            "estimated_minutes": 120, "difficulty": "Medium"}
