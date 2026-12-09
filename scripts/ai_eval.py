"""Deterministic synthetic-label evaluation. NOT an evaluation of real students."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.planner import evaluate_synthetic_model

if __name__ == '__main__':
    print(json.dumps(evaluate_synthetic_model(500), indent=2))
