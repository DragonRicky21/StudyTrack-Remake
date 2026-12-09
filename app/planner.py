"""StudyTrack local ML planner.

The model is explicitly trained on **synthetic, rule-labelled** scheduling examples,
not on student outcomes. It is a demonstration of on-device inference, not evidence
of better study outcomes. It transmits no assignment data outside the app.
"""
from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Protocol, Sequence

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


class PlanningAssignment(Protocol):
    id: int
    title: str
    due_date: date
    difficulty: str
    estimated_minutes: int
    completed: bool


def assignment_features(days_to_due: int, difficulty: str, minutes: int) -> list[float]:
    """Urgency, overdue flag, difficulty and estimated effort; no private text."""
    difficulty_value = {"Easy": 0, "Medium": 1, "Hard": 2}[difficulty]
    return [1.0 / (max(days_to_due, 0) + 1), float(days_to_due < 0),
            difficulty_value / 2.0, min(minutes, 1440) / 1440.0]


def label_synthetic(features: list[float]) -> int:
    """Reference scheduling label made by a transparent hand-written rule."""
    urgency, overdue, difficulty, workload = features
    return int(2.7 * urgency + 1.1 * overdue + 0.8 * difficulty + 0.75 * workload >= 1.35)


@lru_cache(maxsize=1)
def get_model():
    rng = np.random.default_rng(425)
    examples: list[list[float]] = []
    labels: list[int] = []
    for _ in range(3600):
        days = int(rng.integers(-10, 61))
        level = ("Easy", "Medium", "Hard")[int(rng.integers(0, 3))]
        minutes = int(rng.integers(15, 961))
        values = assignment_features(days, level, minutes)
        examples.append(values)
        labels.append(label_synthetic(values))
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=600, random_state=425))
    model.fit(np.array(examples), np.array(labels))
    return model


def evaluate_synthetic_model(sample_size: int = 500) -> dict[str, float | int]:
    """Reproducible holdout evaluation against rule labels ONLY (not real-world efficacy)."""
    rng = np.random.default_rng(526)
    data = []
    expected = []
    for _ in range(sample_size):
        values = assignment_features(
            int(rng.integers(-12, 70)),
            ("Easy", "Medium", "Hard")[int(rng.integers(0, 3))],
            int(rng.integers(15, 961)),
        )
        data.append(values)
        expected.append(label_synthetic(values))
    actual = get_model().predict(np.array(data)).tolist()
    return {"samples": sample_size, "accuracy_against_synthetic_labels":
            round(sum(int(a == b) for a, b in zip(actual, expected)) / sample_size, 4)}


def local_ml_plan(items: Sequence[PlanningAssignment], available_minutes: int,
                  today: date | None = None) -> tuple[list[dict[str, object]], float]:
    """Rank pending assignments with an ML urgency score; bound total allocation."""
    pending = [item for item in items if not item.completed]
    if not pending:
        return [], 1.0
    current = today or date.today()
    feature_rows = [assignment_features((item.due_date - current).days,
                                        item.difficulty, item.estimated_minutes) for item in pending]
    probabilities = get_model().predict_proba(np.array(feature_rows))[:, 1]
    confidence = float(np.min(np.maximum(probabilities, 1.0 - probabilities)))
    ranked = sorted(zip(pending, probabilities),
                    key=lambda row: (-float(row[1]), row[0].due_date, row[0].id))
    remaining = available_minutes
    result: list[dict[str, object]] = []
    for item, probability in ranked:
        if remaining <= 0:
            break
        minutes = min(remaining, item.estimated_minutes)
        days = (item.due_date - current).days
        timing = "overdue" if days < 0 else "due today" if days == 0 else f"due in {days} days"
        result.append({"assignment_id": item.id, "title": item.title, "minutes": minutes,
                       "reason": f"ML urgency score {float(probability):.2f}; {timing}, "
                                 f"{item.difficulty.lower()} difficulty, {item.estimated_minutes} minutes estimated."})
        remaining -= minutes
    return result, round(confidence, 3)
