"""Unit tests for password handling and deterministic fallback planning."""
from datetime import date
from types import SimpleNamespace

from app.main import fallback_plan, make_password_hash, verify_password


def sample(ident: int, due: str, difficulty: str, minutes: int, completed: bool = False):
    return SimpleNamespace(id=ident, title=f"Task {ident}", due_date=date.fromisoformat(due),
                           difficulty=difficulty, estimated_minutes=minutes, completed=completed)


def test_password_hash_is_salted_and_verified():
    first = make_password_hash("strong-pass")
    second = make_password_hash("strong-pass")
    assert first != second
    assert verify_password("strong-pass", first)
    assert not verify_password("wrong-pass", first)
    assert not verify_password("anything", "invalid-hash")


def test_fallback_prioritizes_deadline_then_difficulty():
    items = [sample(1, "2026-12-03", "Hard", 120),
             sample(2, "2026-12-01", "Easy", 60),
             sample(3, "2026-12-01", "Hard", 90)]
    plan = fallback_plan(items, 200)
    assert [p["assignment_id"] for p in plan] == [3, 2, 1]
    assert [p["minutes"] for p in plan] == [90, 60, 50]
    assert sum(p["minutes"] for p in plan) == 200


def test_fallback_skips_completed_and_limits_duration():
    items = [sample(1, "2026-12-01", "Hard", 90, completed=True), sample(2, "2026-12-02", "Easy", 45)]
    plan = fallback_plan(items, 200)
    assert len(plan) == 1
    assert plan[0]["assignment_id"] == 2
    assert plan[0]["minutes"] == 45


def test_fallback_handles_empty_assignments():
    assert fallback_plan([], 30) == []
