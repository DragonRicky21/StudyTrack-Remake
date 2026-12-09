# Deployment

StudyTrack uses Railway for the app and PostgreSQL. The web service runs the Docker image produced by GitHub Actions and exposes the app through Railway's HTTPS domain.

## Services

**Postgres:** Managed PostgreSQL service with persistent storage. The database is private to the Railway project.

**StudyTrack:** Container image `ghcr.io/proralph12-exe/study_track:production`, published by the CI workflow only after its tests and container smoke check pass. The health endpoint is `/health`, which checks database connectivity.

## Railway configuration

1. Create a Railway project with a PostgreSQL service named `Postgres`.
2. Add a service from the Docker image `ghcr.io/proralph12-exe/study_track:production`. Make the GHCR package public, or provide Railway registry access.
3. Set the following variables on the StudyTrack service:

   | Name | Value |
   | --- | --- |
   | `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
   | `SESSION_SECRET` | Randomly generated secret, at least 32 bytes |
   | `COOKIE_SECURE` | `true` |
   | `OPENAI_API_KEY` | Optional provider key, stored as a Railway secret |
   | `OPENAI_MODEL` | `gpt-4o-mini` if external planning is enabled |

4. Generate a public HTTPS domain for the web service. The container listens on Railway's `PORT`.
5. Set the health-check path to `/health` (also defined in `railway.json`).
6. Enable **Configure Auto Updates** for the `production` image tag, with the `Anytime` maintenance window. The service is then updated when Railway detects a new image digest.

The image is built once by GitHub Actions, tested, tagged with the exact commit SHA, and promoted to `production`. Railway pulls that published image without rebuilding application code.

## Continuous delivery

Pull requests run validation, Python tests, planner checks and the browser journey. A merge to `main` runs the same checks, builds the image and performs a container health test. Only a successful run publishes the `production` image tag. Railway's image update setting picks up that tag and deploys it. The Railway health check prevents a container with a failing database connection from becoming healthy.

Railway image-update detection is not instantaneous. Release timing depends on Railway's registry polling and selected update window.

A scheduled GitHub Actions health check is available in `.github/workflows/cloud-smoke.yml`; set `STUDYTRACK_PUBLIC_URL` as a repository variable to enable it.

## Rollback

Select an earlier successful deployment from the Railway deployment history and redeploy it, or select an earlier immutable image tag (a commit SHA) for the StudyTrack service.

## Local Docker

```bash
cp .env.example .env
docker compose up --build
docker compose run --rm web sh scripts/test_all.sh
docker compose down
```

Only store live secrets in Railway's variable settings or GitHub Secrets. Do not commit `.env` files or access tokens.

## Revision verification

The updated image records its Git commit SHA in `STUDYTRACK_REVISION`, exposed by `GET /version`. After promotion and Railway deployment, run `Verify live deployment` with the expected SHA and repository variable `STUDYTRACK_PUBLIC_URL`. The workflow is manually dispatched (not scheduled), checks HTTPS `/health` and `/version`, and uploads the results. Compare Railway deployment history and image digests to establish whether the service automatically picked up the image. This verification has not yet been performed on the revised release.
