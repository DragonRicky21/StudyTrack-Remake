# StudyTrack - Testing and final traceability

**Test scope:** automated backend and planning tests run locally. Cloud metrics are recorded separately after deployment.

## Test strategy and observed local results

- **Python automated tests:** 49 passed; 94.56% combined branch-aware coverage across `app/main.py` and `app/planner.py`.
- **Unit tests:** 23 tests across `tests/test_unit.py` (4) and `tests/test_planner_unit.py` (19).
- **API/integration/security tests:** 26 across `tests/test_api.py` and `tests/test_ai_and_security.py`.
- **AI simulation evaluation:** 500 held-out synthetic examples, 98.0% agreement with hand-written synthetic rule labels. This is NOT evidence of real-world study outcomes.
- **Local 500-record API benchmark:** median 10.6 ms; max 141.1 ms (SQLite/TestClient; NOT production browser latency).
- **CI checks:** Ruff, Mypy, Python/JavaScript syntax, Pytest with branch coverage, browser E2E, and a container health check. Confirm their status in GitHub Actions.
- **Cloud checks:** external availability and real-user acceptance tests are recorded separately when run against the public URL.

## Commands

```bash
cp .env.example .env   # set strong secrets
docker compose up --build
docker compose run --rm web sh scripts/test_all.sh
# Local venv alternatives:
python -m pytest --cov=app --cov-branch --cov-fail-under=70 -q
python scripts/ai_eval.py
python scripts/performance_check.py
python scripts/run_e2e.py  # needs a normal browser/network environment
```

## Testing artifacts

- `tests/test_unit.py`: password hashing and deterministic deadline fallback.
- `tests/test_planner_unit.py`: synthetic features, model scoring, ordering, confidence and allocation.
- `tests/test_api.py`: HTTP happy/error paths, persistence, isolation and fallback.
- `tests/test_ai_and_security.py`: ML high/low/error, privacy, input and external provider mock behavior.
- `scripts/run_e2e.py`: local UI journey with Chromium; run on your laptop or in GitHub Actions.
- `scripts/cloud_smoke.sh`: real deployed HTTPS `/health` check.
- `docs/acceptance-template.md`: three outside-team tester records must be completed after a real live launch.

## Final requirements traceability (33 IDs)

| Requirement | Category | Current status | Passing local test / outstanding verification | Implementation |
|---|---|---|---|---|
| FR-101 | Account and Access | Delivered (local verification) | test_register_login_logout; test_bad_registration_password_rejected | app/main.py: RegisterPayload, register, login |
| FR-102 | Account and Access | Delivered (local verification) | test_register_login_logout; test_expired_user_session_cannot_read_records | app/main.py: logout |
| FR-201 | Assignment Management | Delivered (local verification) | test_full_assignment_journey; test_invalid_assignment_is_rejected_without_data_loss | app/main.py: AssignmentPayload, create_assignment |
| FR-202 | Assignment Management | Delivered (local verification) | test_full_assignment_journey; test_authentication_required | app/main.py: list_assignments |
| FR-203 | Assignment Management | Delivered (local verification) | test_full_assignment_journey; test_invalid_assignment_is_rejected_without_data_loss | app/main.py: update_assignment |
| FR-204 | Assignment Management | Delivered (local verification) | test_full_assignment_journey; test_serializer_completed_is_not_overdue | app/main.py: set_completion |
| FR-205 | Assignment Management | Delivered (local verification) | test_full_assignment_journey; test_accounts_cannot_access_each_others_assignments | app/main.py: delete_assignment; app/static/app.js: confirm |
| FR-206 | Assignment Management | Delivered (local verification) | test_serializer_marks_overdue; test_serializer_completed_is_not_overdue | app/main.py: serialize_assignment |
| FR-301 | Planning and Prioritization | Delivered (local verification) | test_fallback_prioritizes_deadline_then_difficulty; test_local_plan_orders_urgent_first | app/main.py: fallback_plan; app/planner.py: local_ml_plan |
| FR-302 | Planning and Prioritization | Delivered (local verification) | test_plan_works_without_external_ai; test_bad_planner_duration_rejected | app/main.py: PlanPayload |
| FR-401 | AI Study Planner | Delivered (local verification) | test_local_ai_selected_when_confident; test_local_plan_never_exceeds_available_minutes | app/planner.py: local_ml_plan; app/main.py: plan |
| FR-402 | AI Study Planner | Delivered (local verification) | test_local_plan_reason_explains_factors; test_high_confidence_ai_response_can_be_shown | app/planner.py: reasons |
| FR-403 | AI Study Planner | Delivered (local verification) | test_local_ai_selected_when_confident; test_model_scores_are_probabilities | app/planner.py: confidence |
| FR-404 | AI Study Planner | Delivered (local verification) | test_local_low_confidence_falls_back; test_local_ai_selected_when_confident | app/main.py: plan (0.70 threshold) |
| FR-405 | AI Study Planner | Delivered (local verification) | test_low_confidence_ai_forces_fallback; test_local_low_confidence_falls_back | app/main.py: plan fallback |
| FR-406 | AI Study Planner | Delivered (local verification) | test_bad_planner_duration_rejected; test_unknown_field_is_rejected | app/main.py: payload validation |
| FR-407 | AI Study Planner | Delivered (local verification) | test_ai_unconfigured_falls_back_safely; test_local_failure_falls_back | app/main.py: fallback_plan |
| FR-408 | AI Study Planner | Delivered (local verification) | test_external_ai_prompt_does_not_include_account_credentials; test_local_plan_reason_explains_factors | app/main.py: bounded planner-only prompt |
| FR-409 | AI Study Planner | Delivered (local verification) | test_local_ai_selected_when_confident; test_low_confidence_ai_forces_fallback | app/main.py: advice notice; app/static/app.js |
| FR-501 | Data Handling | Delivered (local verification) | test_persistence_across_app_recreation; test_full_assignment_journey | app/main.py: Assignment database records |
| FR-502 | Data Handling | Delivered (local verification) | test_accounts_cannot_access_each_others_assignments; test_authentication_required | app/main.py: own_assignment and authenticated_user |
| NFR-01 | Performance | Partly delivered / externally unverified | scripts/performance_check.py (API only; UI/live pending) | See linked implementation and tests |
| NFR-02 | Performance | Partly delivered / externally unverified | test_full_assignment_journey (latency target not fully load tested) | See linked implementation and tests |
| NFR-03 | Performance | Partly delivered / externally unverified | test_ai_unconfigured_falls_back_safely; test_external_ai_prompt_does_not_include_account_credentials (timeout parameter) | See linked implementation and tests |
| NFR-04 | Security & Privacy | Delivered (local verification) | test_authentication_required; test_expired_user_session_cannot_read_records | See linked implementation and tests |
| NFR-05 | Security & Privacy | Delivered (local verification) | test_accounts_cannot_access_each_others_assignments | See linked implementation and tests |
| NFR-06 | Security & Privacy | Delivered (local verification) | test_external_ai_prompt_does_not_include_account_credentials | See linked implementation and tests |
| NFR-07 | Reliability & Fault Tolerance | Delivered (local verification) | test_ai_unconfigured_falls_back_safely; test_local_failure_falls_back | See linked implementation and tests |
| NFR-08 | Reliability & Fault Tolerance | Delivered (local verification) | test_invalid_assignment_is_rejected_without_data_loss | See linked implementation and tests |
| NFR-09 | Usability | Partly delivered / externally unverified | Acceptance testing on the deployed URL | See linked implementation and tests |
| NFR-10 | Usability | Delivered (local verification) | test_invalid_assignment_is_rejected_without_data_loss + required labels in app/static/index.html | See linked implementation and tests |
| NFR-11 | Usability | Partly delivered / externally unverified | Cross-device/browser walkthrough | See linked implementation and tests |
| NFR-12 | Accessibility | Partly delivered / externally unverified | Keyboard-only audit | See linked implementation and tests |

**Test interpretation:** Automated test results describe local implementation behavior. Live response times, uptime and acceptance outcomes are measured on the deployed service.
## Post-grading revision checks (pending remote verification)

`tests/test_postgresql.py` uses a disposable PostgreSQL schema for each test, requires a dedicated `*_test` database, and checks CRUD, owner isolation, persistence and fallback. `REQUIRE_POSTGRES=1` makes missing configuration a failure in the PostgreSQL CI job. `scripts/compose_verify.py` exercises a real Compose down/up persistence check; `scripts/load_test.js` is a bounded localhost-only k6 test of a 500-record workload. CI runs `pip-audit` and Bandit and expands the mypy scope. The browser script additionally checks horizontal overflow at 360, 730, 1130 and 1920 px and keyboard focus on principal dashboard controls. These checks need genuine CI artifacts; see [revision evidence instructions](revision/README.md). Local SQLite tests remain separate.
