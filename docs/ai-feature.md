# AI Study Planner - design, evaluation and safeguards

## What works locally

StudyTrack ranks open assignments using a local scikit-learn logistic regression model. Input is limited to numeric due-date urgency, overdue flag, difficulty and estimated effort; personal account identifiers, course names, and assignment titles are not features. The score is used to suggest a study order and bounded time allocations. Model confidence under `0.70`, unexpected exceptions, or unavailable AI always produce a deterministic deadline-first fallback.

## Training provenance and limitations

The model is trained deterministically at runtime on 3,600 **synthetic scheduling examples**, generated with fixed seed 425 and labeled using a transparent urgency rule. The holdout evaluation uses an independent random seed (526), 500 examples, and has **98.0% agreement with synthetic labels** in the local evaluation. This does not demonstrate educational benefit, generalization to real students, or calibrated confidence. The model mainly learns the instructor-style example rule. There is no claim of natural-language understanding.

## Optional external AI mode

When the student explicitly selects the external-sharing checkbox and `OPENAI_API_KEY` is configured, the backend may request a scheduling recommendation from the HTTPS `api.openai.com` chat-completions endpoint (model configurable with `OPENAI_MODEL`). Only assignment IDs, title, course, due date, time and difficulty are sent; passwords, email and name are excluded. Titles could still contain personal data entered by the user, so consent is essential. The request has a 7-second timeout and requires valid unique assignment IDs plus a self-reported confidence >= 0.70. Low confidence, malformed JSON, missing key or timeouts yield a deadline-first fallback. The external provider path is optional and exercised in the automated suite with mocked HTTP responses.

## Risk, bias, ethics

- Synthetic cases can encode simplistic assumptions about effort and urgency; users should not treat a suggested order as authoritative.
- Model and external LLM confidence are **not calibrated probabilities**. The 0.70 gate is a conservative interface rule, not a measured error guarantee.
- The student can ignore recommendations; the planner never changes assignments or solves academic coursework.
- Local-model inference sends no data off-device/server; optional external calls need opt-in.
- No individual medical, educational or employment decisions should be based on these scores.

## Verification examples

- `tests/test_planner_unit.py` validates numeric feature handling, deterministic evaluation, ordering, and time allocation.
- `tests/test_ai_and_security.py` validates high-confidence success, low-confidence fallback, exceptions, no credential leakage in the external prompt and trusted host policy.
- `tests/test_api.py` validates missing-key and low-confidence responses.
- `python scripts/ai_eval.py` prints the synthetic-label accuracy.

Model recommendations should be evaluated with real users before treating the synthetic accuracy as a meaningful outcome measure.
