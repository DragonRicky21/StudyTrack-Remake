# Manual testing checklist

Local scripted API tests: see `docs/testing.md`. For professor assessment and cloud evidence, manually check the following after Docker/cloud launch. Do not mark PASS before actually running the step.

| Scenario | Steps | Expected | Local status | Cloud status |
|---|---|---|---|---|
| New account | Register valid credentials | Signed in and empty dashboard | API PASS | NOT TESTED |
| Add assignment | Fill required fields, save | Saved card appears | API PASS | NOT TESTED |
| Edit assignment | Edit title, save, reload | Updated title persists | API PASS | NOT TESTED |
| Complete/reopen | Toggle status | Correct badge and counts | API PASS | NOT TESTED |
| Delete confirm/cancel | Cancel then confirm | Cancel preserves, confirm removes | Browser test pending | NOT TESTED |
| Session isolation | Attempt to access second account's task | Denied, no data leaked | API PASS | NOT TESTED |
| Study planner | Request 60-minute plan | >=1 task within allotted time, or empty state | API PASS | NOT TESTED |
| AI failure | Force unavailable or low confidence | Deadline-first fallback + notice | API PASS (mock) | NOT TESTED |
| Database restart | Restart Docker db/web | Assignments still present | NOT TESTED | NOT TESTED |
| Cloud smoke | Open `https://DOMAIN/health` | HTTP 200, DB connected | NOT TESTED | NOT TESTED |
