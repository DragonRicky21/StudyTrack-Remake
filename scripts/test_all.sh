#!/bin/sh
set -eu
python -m compileall -q app tests
python -m ruff check app tests
python -m mypy app scripts/compose_verify.py scripts/ai_eval.py
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=70 -q
python scripts/ai_eval.py
