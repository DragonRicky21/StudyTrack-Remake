# StudyTrack user guide

## Open and sign in

For local development, run `docker compose up --build` and visit `http://localhost:8000`. On a deployed version, visit the actual public HTTPS URL supplied by your team. Create an account (name, email, password of at least eight characters), or sign in to an existing account.

## Create an assignment

Under **New assignment**, fill in course, assignment name, due date, estimated time and difficulty. Click **Add assignment**. If an input is invalid, correct the field and try again. Your account's database record is saved automatically.

## View progress

The dashboard sorts active assignments by due date and shows total open, completed and due-soon counts. Overdue open tasks are labeled; completed tasks stay visible.

## Edit, complete, reopen, delete

On an assignment card, click **Edit** to change details and save. Use **Complete** to mark it finished, **Reopen** to change it back, or **Delete** and confirm when it is no longer needed. Deleting is permanent.

## Build a study plan

Choose available minutes and click **Build study plan**. By default the application runs a local ML urgency scorer trained on synthetic examples. If confidence is low, it automatically shows a deadline-first rule-based plan. You can optionally opt in to send limited assignment details to an external AI provider **only if the server has been configured with a provider key**. Plans are suggestions and do not alter assignments.

## Sign out

Click **Sign out**. Other signed-in accounts cannot access your assignments through the application's API.

## Troubleshooting

- Unable to connect: verify the web service is running and `/health` works.
- Assignment rejected: inspect the required fields and 15-1440 minute time limit.
- Planner says fallback: no key was configured, confidence was low, or AI was unavailable. Your saved assignments remain intact.
- Lost password: this MVP does not implement email-based password reset; do not use a valued personal account until that workflow is available.
