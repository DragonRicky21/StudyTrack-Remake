# StudyTrack

StudyTrack is a COMP 425 project by Rafael Ramirez and Ricardo Jimenez. It's an assignment tracker with a study planner for students managing coursework across multiple classes.

The application lets students create an account, add assignments, edit them, track completion, and see upcoming work. Assignments are saved in PostgreSQL when deployed, and each account has its own data. The study planner suggests an order and time allocation using a local model, with a deadline-first fallback when the model can't return a reliable result.

## Run locally

You'll need Docker and Docker Compose.

```bash
cp .env.example .env
# Set your own POSTGRES_PASSWORD and SESSION_SECRET in .env
docker compose up --build
```

Open http://localhost:8000. To stop, run `docker compose down`. The database stays in a Docker volume.

## Tests

```bash
docker compose run --rm web sh scripts/test_all.sh
```

The test suite covers account access, assignment management, planning, input validation and data isolation. The repository also includes browser tests, an AI evaluation, and a health-check script.

## Cloud hosting

StudyTrack uses the same Dockerfile locally and in the cloud. Production is designed for Railway with a PostgreSQL service and HTTPS public domain. See [deployment](docs/deployment.md) for service configuration.

## Repository

- `app/` – FastAPI backend, web interface, planning logic
- `tests/` – unit, API and security tests
- `scripts/` – test, performance and smoke utilities
- `docs/` – specifications, design diagrams, test documentation and user guide
- `.github/workflows/` – test and container-build pipeline
- `Dockerfile`, `docker-compose.yml` – containers for local development
- `railway.json` – cloud health-check and deployment settings

## Documentation

[Requirements](docs/requirements.md) · [Design](docs/design.md) · [AI planner](docs/ai-feature.md) · [Testing](docs/testing.md) · [Deployment](docs/deployment.md) · [User guide](docs/user-guide.md) · [Team](docs/team-process.md)

## Post-grading revision

See [revision instructions and evidence limits](docs/revision/README.md) for the new PostgreSQL, Compose, CI, k6, security and deployment checks. These are prospective revisions; new external results must be recorded after execution.
