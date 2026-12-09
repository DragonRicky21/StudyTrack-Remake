"""Seed/check a disposable Compose deployment across down/up; never run on production."""
from __future__ import annotations

import argparse
import json
import secrets
import time
from pathlib import Path
from uuid import uuid4

import httpx

BASE = "http://127.0.0.1:8000"


def wait_health() -> None:
    for _ in range(90):
        try:
            response = httpx.get(BASE + "/health", timeout=2)
            if response.status_code == 200 and response.json().get("database") == "connected":
                print("PASS: local Compose web and database healthy")
                return
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError("Compose health check timed out")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["seed", "check"])
    parser.add_argument("state", type=Path)
    args = parser.parse_args()
    wait_health()
    with httpx.Client(base_url=BASE, timeout=10) as client:
        if args.phase == "seed":
            user = {"email": f"compose-{uuid4().hex}@example.test", "password": secrets.token_urlsafe(24)}
            result = client.post("/api/register", json={"name": "Compose Test", **user})
            assert result.status_code == 201, result.text
            task = {"course": "COMP 425", "title": "Compose volume persistence", "due_date": "2027-01-01", "estimated_minutes": 60, "difficulty": "Hard"}
            response = client.post("/api/assignments", json=task)
            assert response.status_code == 201, response.text
            args.state.write_text(json.dumps({"user": user, "id": response.json()["id"]}))
            args.state.chmod(0o600)
            print("PASS: account and assignment created before restart")
        else:
            state = json.loads(args.state.read_text())
            assert client.post("/api/login", json=state["user"]).status_code == 200
            entries = client.get("/api/assignments").json()
            assert any(item["id"] == state["id"] and item["title"] == "Compose volume persistence" for item in entries)
            assert client.delete(f'/api/assignments/{state["id"]}').status_code == 200
            args.state.unlink()
            print("PASS: PostgreSQL data survived Compose down/up; test assignment removed")


if __name__ == "__main__":
    main()
