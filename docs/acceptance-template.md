# Outside-team live acceptance testing (REQUIRES REAL PARTICIPANTS)

**Status: NOT COMPLETED.** Milestone 6 requires three people who are not Rafael or Ricardo to use the **publicly deployed** app. Do not invent people, URLs, outcomes or fixes.

## Test protocol

Each person uses the real live HTTPS URL on their own device and attempts: (1) create/login; (2) add an assignment; (3) edit it; (4) complete/reopen it; (5) generate a study plan and explain whether it seems sensible; (6) log out and log back in, confirming persistence. Record the task timing, any problem and what was changed.

| Tester (non-team, with consent) | Device/browser | Live URL/date | Tasks attempted | Success/Fail | Problems | Change made after feedback | Retest result |
|---|---|---|---|---|---|---|---|
| Tester A (to be recruited) | PENDING | PENDING | PENDING | NOT TESTED | PENDING | PENDING | PENDING |
| Tester B (to be recruited) | PENDING | PENDING | PENDING | NOT TESTED | PENDING | PENDING | PENDING |
| Tester C (to be recruited) | PENDING | PENDING | PENDING | NOT TESTED | PENDING | PENDING | PENDING |

### Acceptance criteria

- Account can be created and signed in using valid inputs; invalid password and missing required fields show clear errors.
- User can add, edit, complete, reopen and delete the **same** assignment.
- Assignment survives browser reload/log-out/login and remains isolated from other accounts.
- Study plan never allocates more than the selected available minutes; low-confidence/unavailable AI shows a clear fallback.
- When possible, first-time task creation takes no more than 60 seconds without instruction (NFR-09).

**Record actual evidence** (anonymous user labels, consent, dates, failure details) in this file after deployment, then commit it.
