"""Unit-level tests: no HTTP, no database, no network."""
from datetime import date
from types import SimpleNamespace

import numpy as np
import pytest

from app.main import fallback_plan, make_password_hash, serialize_assignment, verify_password
from app.planner import (
    assignment_features, evaluate_synthetic_model, get_model, label_synthetic, local_ml_plan,
)


def item(ident=1, due='2026-12-08', difficulty='Medium', minutes=60, completed=False):
    return SimpleNamespace(id=ident, course='COMP 425', title=f'Task {ident}', due_date=date.fromisoformat(due),
                           difficulty=difficulty, estimated_minutes=minutes, completed=completed)


def test_features_capture_urgency():
    features = assignment_features(0, 'Hard', 120)
    assert features[0] == 1.0 and features[2] == 1.0


def test_features_flag_overdue():
    features = assignment_features(-3, 'Easy', 30)
    assert features[1] == 1.0


def test_features_long_time_clamped():
    assert assignment_features(10, 'Medium', 5000)[3] == 1.0


def test_features_invalid_difficulty():
    with pytest.raises(KeyError):
        assignment_features(1, 'Unknown', 50)


def test_synthetic_label_overdue_is_urgent():
    assert label_synthetic(assignment_features(-2, 'Hard', 180)) == 1


def test_synthetic_label_far_easy_is_not_urgent():
    assert label_synthetic(assignment_features(60, 'Easy', 15)) == 0


def test_model_is_cached():
    assert get_model() is get_model()


def test_model_scores_are_probabilities():
    x = np.array([assignment_features(0, 'Hard', 180), assignment_features(60, 'Easy', 30)])
    p = get_model().predict_proba(x)
    assert p.shape == (2, 2)
    assert np.all((p >= 0) & (p <= 1))
    assert np.allclose(p.sum(axis=1), 1.0)


def test_synthetic_evaluation_is_reproducible():
    assert evaluate_synthetic_model(80) == evaluate_synthetic_model(80)


def test_local_plan_empty():
    assert local_ml_plan([], 60) == ([], 1.0)


def test_local_plan_skips_completed():
    rows, confidence = local_ml_plan([item(1, completed=True), item(2)], 120, today=date(2026, 12, 6))
    assert [entry['assignment_id'] for entry in rows] == [2]
    assert 0 <= confidence <= 1


def test_local_plan_never_exceeds_available_minutes():
    rows, _ = local_ml_plan([item(1, minutes=200), item(2, minutes=400)], 70, today=date(2026, 12, 6))
    assert sum(int(entry['minutes']) for entry in rows) == 70


def test_local_plan_reason_explains_factors():
    rows, _ = local_ml_plan([item()], 60, today=date(2026, 12, 6))
    assert 'difficulty' in str(rows[0]['reason'])
    assert 'due in 2 days' in str(rows[0]['reason'])


def test_local_plan_orders_urgent_first():
    rows, _ = local_ml_plan([item(1, '2027-01-15', 'Easy'), item(2, '2026-12-06', 'Hard')],
                            120, today=date(2026, 12, 6))
    assert rows[0]['assignment_id'] == 2


def test_password_rejects_other_user_password():
    hashed = make_password_hash('my-private-password')
    assert not verify_password('someone-elses-password', hashed)


def test_serializer_marks_overdue():
    data = serialize_assignment(item(due='2021-01-01'))
    assert data['overdue'] is True


def test_serializer_completed_is_not_overdue():
    data = serialize_assignment(item(due='2021-01-01', completed=True))
    assert data['overdue'] is False


def test_fallback_ignores_completed():
    assert fallback_plan([item(completed=True)], 60) == []


def test_fallback_respects_available_time():
    result = fallback_plan([item(1, minutes=120), item(2, minutes=120)], 100)
    assert sum(int(r['minutes']) for r in result) == 100
