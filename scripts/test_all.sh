#!/bin/sh
set -eu
python -m compileall -q app tests
python -m ruff check app tests
python -m mypy --follow-imports=skip --ignore-missing-imports app/main.py app/planner.py
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=70 -q
python scripts/ai_eval.py
