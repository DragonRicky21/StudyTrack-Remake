# StudyTrack - Final Living Design (Milestones 5-6)

December 2026 | Rafael Ramirez and Ricardo Jimenez | Repository: https://github.com/proralph12-exe/Study_Track

## Changes from Milestone 3 / professor feedback

- Expanded one tiny class diagram into three readable, separately scoped class diagrams.
- Replaced linear flowchart substitutes with four true `sequenceDiagram` files (participants, lifelines, `alt` branches).
- Split every diagram into its own source file for readable viewing in GitHub.
- Updated design to a database-backed FastAPI MVP; local scikit-learn model plus optional opt-in external AI.
- The conceptual In Progress state is not stored by the final MVP: the persisted flag is open/completed.

## What runs separately

Browsers connect to the FastAPI web service over Railway HTTPS. PostgreSQL is the persistent data store; local ML runs inside the application container. External AI is optional and consent-based. Supports FR-101, FR-201, FR-401, FR-501, NFR-04, NFR-07.

Source file: [`01_container.mmd`](diagrams/01_container.mmd)

```mermaid
flowchart LR
  Student([Student]) -->|HTTPS| Browser[Web browser]
  Browser -->|HTTPS JSON| App[StudyTrack Web / API<br/>Railway Docker service]
  App -->|SQL private network| DB[(Railway PostgreSQL<br/>Persistent database)]
  App -->|In-process features| Local[Local study planner]
  App -->|Confidence below 0.70| Fallback[Deadline-based fallback]
  App -.->|Opt-in HTTPS| External[Optional external AI API]
```


## Domain model

User owns many assignments; user_id determines access. Supports FR-201-206, FR-501-502.

Source file: [`02_class_domain.mmd`](diagrams/02_class_domain.mmd)

```mermaid
classDiagram
  class User {
    +int id
    +str name
    +str email
    +str password_hash
    +datetime created_at
  }
  class Assignment {
    +int id
    +int user_id
    +str course
    +str title
    +date due_date
    +int estimated_minutes
    +str difficulty
    +bool completed
    +datetime created_at
  }
  User "1" --> "0..*" Assignment : owns
```

## Planning package

The local scorer, optional LLM, and deterministic fallback work on a limited assignment protocol. Supports FR-301-302, FR-401-409.

Source file: [`02_class_planning.mmd`](diagrams/02_class_planning.mmd)

```mermaid
classDiagram
  class PlanningAssignment {
    <<protocol>>
    +int id
    +date due_date
    +str difficulty
    +int estimated_minutes
    +bool completed
  }
  class LocalMLPlanner {
    +assignment_features(days, difficulty, minutes)
    +get_model()
    +local_ml_plan(items, available_minutes)
    +evaluate_synthetic_model(sample_size)
  }
  class DeadlineFallback {
    +fallback_plan(items, available_minutes)
  }
  class ExternalLLMPlanner {
    +external_ai_plan(items, available_minutes)
  }
  LocalMLPlanner ..> PlanningAssignment : reads
  DeadlineFallback ..> PlanningAssignment : reads
  ExternalLLMPlanner ..> PlanningAssignment : reads
```

## API schema and routes

Validated payloads separate request contracts from assignment/plan endpoints. Supports FR-101, FR-201-206, NFR-08-10.

Source file: [`02_class_api.mmd`](diagrams/02_class_api.mmd)

```mermaid
classDiagram
  class RegisterPayload {
    +str name
    +str email
    +str password
    +normalize_email()
  }
  class AssignmentPayload {
    +str course
    +str title
    +date due_date
    +int estimated_minutes
    +difficulty
  }
  class PlanPayload {
    +int available_minutes
    +bool allow_external_ai
  }
  class AssignmentRoutes {
    +create_assignment()
    +list_assignments()
    +update_assignment()
    +set_completion()
    +delete_assignment()
  }
  class PlanRoutes {
    +plan()
  }
  AssignmentRoutes ..> AssignmentPayload : validates
  PlanRoutes ..> PlanPayload : validates
```

## Sequence: create assignment

UC2; precondition signed in. Shows validation, DB save, and refresh; negative branch is 401/422.

Source file: [`03_seq_create.mmd`](diagrams/03_seq_create.mmd)

```mermaid
sequenceDiagram
  autonumber
  actor Student
  participant UI as Browser UI
  participant API as FastAPI
  participant DB as PostgreSQL
  Student->>UI: Submit course, title, date, time, difficulty
  UI->>API: POST /api/assignments
  API->>API: Authenticate session and validate payload
  alt Bad input or no session
    API-->>UI: HTTP 401 or 422 + field error
    UI-->>Student: Show error; preserve form
  else Valid input
    API->>DB: Insert assignment for current user
    DB-->>API: Committed record ID
    API-->>UI: HTTP 201 + saved record
    UI->>API: GET /api/assignments
    API->>DB: Query own assignments
    DB-->>API: Current list
    API-->>UI: Updated list
    UI-->>Student: Show saved assignment
  end
```

## Sequence: maintain assignment

UC4; precondition assignment is owned. Invalid ownership and cancel delete are explicit alt branches.

Source file: [`03_seq_edit_delete.mmd`](diagrams/03_seq_edit_delete.mmd)

```mermaid
sequenceDiagram
  autonumber
  actor Student
  participant UI as Browser UI
  participant API as FastAPI
  participant DB as PostgreSQL
  Student->>UI: Edit or delete assignment
  alt Edit
    UI->>API: PUT /api/assignments/{id}
    API->>DB: Find current user's assignment
    alt Not owned or invalid
      API-->>UI: HTTP 404 or 422
    else Valid and owned
      API->>DB: Commit updated details
      API-->>UI: HTTP 200 + updated item
    end
  else Delete
    UI-->>Student: Show confirmation dialog
    alt Cancel
      UI-->>Student: Leave assignment unchanged
    else Confirm
      UI->>API: DELETE /api/assignments/{id}
      API->>DB: Delete only if owned
      DB-->>API: Deleted or missing
      API-->>UI: HTTP 200 or 404
    end
  end
```

## Sequence: local planning

UC5; signed in with active assignments. Confidence gate and deterministic fallback shown.

Source file: [`03_seq_ai_local.mmd`](diagrams/03_seq_ai_local.mmd)

```mermaid
sequenceDiagram
  autonumber
  actor Student
  participant UI as Browser UI
  participant API as Plan API
  participant DB as PostgreSQL
  participant ML as Local ML model
  Student->>UI: Enter available minutes
  UI->>API: POST /api/plan (external opt-in=false)
  API->>DB: Query user's open assignments
  DB-->>API: Due dates, time and difficulty
  API->>ML: Score numeric scheduling features
  ML-->>API: Ordered IDs + confidence
  alt Confidence >= 0.70
    API-->>UI: ML suggestions with explanations and disclaimer
  else Confidence < 0.70 or model error
    API->>API: Deadline-first bounded time allocation
    API-->>UI: Deterministic fallback with notice
  end
  UI-->>Student: Display editable suggestions
```

## Sequence: OPTIONAL external-AI fallback

UC6; explicit user opt-in. No key, timeout, malformed output, low confidence all fall back.

Source file: [`03_seq_ai_fallback.mmd`](diagrams/03_seq_ai_fallback.mmd)

```mermaid
sequenceDiagram
  autonumber
  actor Student
  participant UI as Browser UI
  participant API as Plan API
  participant DB as PostgreSQL
  participant AI as External AI (opt-in)
  Student->>UI: Tick external AI checkbox and request plan
  UI->>API: POST /api/plan (external opt-in=true)
  API->>DB: Query only student's active assignments
  DB-->>API: Planning details
  API->>API: Remove account identifiers and secrets
  alt External AI key configured
    API->>AI: HTTPS bounded request, timeout 7s
    alt JSON valid and self-reported confidence >=0.70
      AI-->>API: Ranked assignment IDs and reasons
      API-->>UI: AI suggestions with disclaimer
    else Timeout, malformed, low confidence or invalid IDs
      AI-->>API: Error or rejected reply
      API->>API: Deadline-first fallback
      API-->>UI: Fallback and reason
    end
  else No key configured
    API->>API: Deadline-first fallback
    API-->>UI: Fallback and availability notice
  end
  UI-->>Student: Display plan; no changes to assignments
```

## Assignment lifecycle

Open and complete are implemented; in progress is conceptual from M3 and not persisted. Includes edit/reopen/delete transitions. Supports FR-204-205.

Source file: [`04_state.mmd`](diagrams/04_state.mmd)

```mermaid
stateDiagram-v2
  [*] --> NotStarted: Add assignment
  NotStarted --> InProgress: Begin coursework (conceptual)
  InProgress --> Completed: Mark complete
  NotStarted --> Completed: Mark complete directly
  Completed --> NotStarted: Reopen
  InProgress --> NotStarted: Reset progress (conceptual)
  NotStarted --> Deleted: Confirm delete
  InProgress --> Deleted: Confirm delete
  Completed --> Deleted: Confirm delete
  Deleted --> [*]
  note right of InProgress
    Not persisted in the current MVP:
    only open/completed are stored.
  end note
```

## Persistent database

Only USER and ASSIGNMENT are persisted; unique email, user foreign key, due-date index, and user isolation. Supports FR-501-502.

Source file: [`05_erd.mmd`](diagrams/05_erd.mmd)

```mermaid
erDiagram
  USER ||--o{ ASSIGNMENT : owns
  USER {
    int id PK
    string name
    string email UK
    string password_hash
    datetime created_at
  }
  ASSIGNMENT {
    int id PK
    int user_id FK
    string course
    string title
    date due_date
    int estimated_minutes
    string difficulty
    boolean completed
    datetime created_at
  }
```

## Cloud deployment

GitHub Actions builds and tests the application image. Successful image releases are published to GHCR. Railway deploys the verified image, provides HTTPS access, and connects to managed PostgreSQL. The database is checked by `/health`.

Source file: [`06_deployment.mmd`](diagrams/06_deployment.mmd)

```mermaid
flowchart TB
  PR[Feature branch / pull request] --> CI[GitHub Actions<br/>Tests lint typecheck and browser E2E]
  CI -->|Reviewed merge| Main[main branch]
  Main --> Build[CI builds Docker image tagged with commit SHA]
  Build --> Test[Container smoke check]
  Test -->|Pass| Promote[Promote verified image to GHCR production tag]
  Promote -->|Image auto update| Railway[Railway web service HTTPS]
  Railway --> PG[(Railway Postgres persistent storage)]
  Railway --> Health[/health and database readiness]
  Config[Railway secret variables] -.-> Railway
  Health --> Monitoring[Public URL smoke monitoring]
```

## AI feature

Local synthetic-trained inference works without a key; optional external calls require consent. Low confidence and errors fall back. No academic content generation.

Source file: [`07_ai_pipeline.mmd`](diagrams/07_ai_pipeline.mmd)

```mermaid
flowchart TD
  Start[Student selects available minutes] --> Validate{Valid duration and active assignments?}
  Validate -- No --> Error[Field-specific error / empty-state notice]
  Validate -- Yes --> Consent{External AI explicitly selected?}
  Consent -- No --> Features[Numeric-only feature extraction: due date, difficulty, time]
  Features --> Model[Locally trained logistic regression on synthetic rule labels]
  Model --> Gate{Model confidence >= 0.70?}
  Gate -- Yes --> Show[Show ranked plan with reasons and caveat]
  Gate -- No --> Fallback[Deadline-first deterministic plan]
  Consent -- Yes --> Minimize[Remove name, email, password; bounded planning prompt]
  Minimize --> Provider{HTTPS provider configured and responds <= 7s?}
  Provider -- No --> Fallback
  Provider -- Yes --> Inspect{IDs valid and confidence >= 0.70?}
  Inspect -- No --> Fallback
  Inspect -- Yes --> Show
  Fallback --> Notice[Display clear fallback notice; do not modify records]
  Show --> End[Student can follow or ignore suggestions]
  Notice --> End
```
