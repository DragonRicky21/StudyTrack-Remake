# StudyTrack — Milestone 3: Formal Analysis & Design Document

**Course:** COMP 425  
**Team:** Rafael Ramirez and Ricardo Jimenez  
**Date:** October 23, 2026  
**Repository:** [ADD TEAM GITHUB REPOSITORY URL]  
**Release tag:** `milestone-3` (create when committed)

> This is a **design specification**, not a declaration that all proposed services are implemented. The October 7 prototype supports a local dashboard and adding assignments during a session; subsequent progress updates describe browser persistence. Full accounts, server persistence, CRUD, and the AI planner are intended future development.

## 2. Executive Summary

StudyTrack is a student-focused assignment planner. Students can track coursework with titles, courses, due dates, estimated work time, difficulty, and completion status, then request an optional AI-assisted study order. This design addresses missed deadlines and workload uncertainty while keeping the MVP limited to assignments, dashboards, accounts, and planning assistance. Three major decisions shape the architecture: **(1)** keep the web UI and authenticated API distinct to protect owner-scoped records; **(2)** isolate the AI planner behind a service boundary to preserve core task management when the model is unavailable; and **(3)** validate every AI response and use deterministic, deadline-first fallback on timeouts, invalid output, or confidence below **0.70**. Persistent student and assignment data is represented in a relational model, while the external AI provider only receives a minimized request. This design extends Milestone 2's behavior and measurable targets without redefining the earlier scope.

## 3. Changes Since Milestone 2

| Requirement | Change | Reason |
|---|---|---|
| FR-101–FR-502 | No change to required behavior or IDs | Preserve approved scope and traceability. |
| NFR-01–NFR-12 | No target changes | Preserve testable acceptance thresholds. |
| Design clarification (not new FR) | Suggest status `Not Started`, `In Progress`, `Completed` | Make lifecycle and UI behavior explicit. |
| Design clarification (not new FR) | Define structured AI response and source marker | Support trustworthy validation and fallback. |
| Design clarification (not new FR) | Specify candidate cloud, API and storage components | Milestone 3 now permits solution-level decisions. |

## 4. Architecture Overview — Diagram 1: Container

**Question:** What runs separately and how do the parts communicate? The browser UI calls the authenticated assignment API over HTTPS; the API accesses the database and invokes a separate planner boundary. An external model receives only a sanitized planning request. This separation keeps normal dashboard operations independent of AI availability. **Supports:** FR-101, FR-202, FR-407, FR-501; NFR-01, NFR-04, NFR-07.

```mermaid
flowchart LR
    Student[Student / Browser] -->|HTTPS| UI[StudyTrack Web UI]
    UI -->|HTTPS JSON| API[Application API]
    API -->|Authenticated queries| DB[(Assignment Database)]
    API -->|Bounded planning request| Planner[Planning Service]
    Planner -->|Sanitized prompt via HTTPS| AI[External AI Provider]
    AI -->|Candidate plan| Planner
    Planner -->|Validated plan or fallback| API
    API -->|Dashboard + plan| UI
```

## 5. Structural Design

### Diagram 2: Class (application domain)

**Question:** What classes exist and what do they know and do? The AssignmentService owns validated CRUD operations; the PlannerService owns suggestions and deterministic fallback; the gateway isolates the model provider. StudentAccount owns Assignments and StudyPlan contains ordered PlanItems. **Supports:** FR-201–205, FR-401–405, FR-501.

```mermaid
classDiagram
    class StudentAccount {
      +id: UUID
      +email: string
      +passwordHash: string
      +authenticate()
      +endSession()
    }
    class Assignment {
      +id: UUID
      +ownerId: UUID
      +course: string
      +title: string
      +dueDate: date
      +estimatedMinutes: int
      +difficulty: Difficulty
      +status: AssignmentStatus
      +updateDetails()
      +complete()
    }
    class AssignmentService {
      +createAssignment()
      +listActive()
      +updateAssignment()
      +completeAssignment()
      +deleteAssignment()
    }
    class StudyPlanRequest {
      +availableMinutes: int
      +requestedAt: datetime
      +validate()
    }
    class StudyPlan {
      +id: UUID
      +confidence: decimal
      +source: PlanSource
      +notice: string
      +items: List~PlanItem~
    }
    class PlanItem {
      +assignmentId: UUID
      +position: int
      +suggestedMinutes: int
      +explanation: string
    }
    class PlannerService {
      +generatePlan()
      +validateCandidate()
      +deadlineFallback()
    }
    class AIProviderGateway {
      +requestCandidatePlan()
    }
    StudentAccount "1" --> "0..*" Assignment : owns
    AssignmentService --> Assignment : manages
    PlannerService --> StudyPlanRequest : receives
    PlannerService --> StudyPlan : produces
    StudyPlan "1" *-- "0..*" PlanItem : contains
    PlanItem --> Assignment : references
    PlannerService --> AIProviderGateway : requests
```

### Diagram 4: State (assignment lifecycle)

**Question:** Which states can an assignment occupy? New assignments begin as Not Started, can move to In Progress or Completed, and are only deleted following confirmation. Reopening completed work restores In Progress. The model is proposed design; the current prototype does not yet implement all transitions. **Supports:** FR-203–205 and FR-206.

```mermaid
stateDiagram-v2
    [*] --> NotStarted: create assignment
    NotStarted --> InProgress: student starts work
    InProgress --> NotStarted: reset status
    NotStarted --> Completed: mark complete
    InProgress --> Completed: mark complete
    Completed --> InProgress: reopen work
    NotStarted --> Deleted: delete + confirm
    InProgress --> Deleted: delete + confirm
    Completed --> Deleted: delete + confirm
    Deleted --> [*]
    note right of Deleted
      No longer shown in active list;
      deletion policy controls removal.
    end note
```

## 6. Behavioral Design — Diagram 3: Sequences

### 6.1 UC2 — Create an assignment

**Preconditions:** Student has an active authenticated session and required form fields. A failed authentication or invalid field returns an error without inserting data; a valid request saves an owned assignment and updates the dashboard. **Supports:** FR-101, FR-201, FR-501; NFR-02, NFR-10.

```mermaid
sequenceDiagram
    actor Student
    participant UI as Web UI
    participant API as Assignment API
    participant Auth as Auth Service
    participant DB as Data Store
    Student->>UI: Enter required fields and submit
    UI->>API: POST /assignments
    API->>Auth: Validate session and owner
    Auth-->>API: Identity or denial
    alt Invalid data or unauthorized
      API-->>UI: Field errors / 401
      UI-->>Student: Show actionable error
    else Valid
      API->>DB: Insert owned assignment
      DB-->>API: Saved ID
      API-->>UI: 201 + assignment
      UI-->>Student: Show new dashboard item
    end
```

### 6.2 UC3 — View dashboard

**Preconditions:** Student authenticated. The API only reads records owned by the student; an empty list yields a friendly empty state. Overdue and order labels are derived from saved values. **Supports:** FR-202, FR-206, FR-301; NFR-01, NFR-11.

```mermaid
sequenceDiagram
    actor Student
    participant UI as Web UI
    participant API as Assignment API
    participant DB as Data Store
    Student->>UI: Open dashboard
    UI->>API: GET /assignments
    API->>DB: Read active records scoped to owner
    DB-->>API: Owned assignments
    API->>API: Calculate overdue flags and ordering
    API-->>UI: List + metadata
    alt No active assignments
      UI-->>Student: Show empty state
    else Active assignments
      UI-->>Student: Show list, status and due dates
    end
```

### 6.3 UC4 — Maintain an assignment

**Preconditions:** Assignment exists and belongs to the student. Edit/complete/delete requests are validated. Deletion requires explicit confirmation; cancellation leaves the record unchanged, and invalid updates do not overwrite saved data. **Supports:** FR-203–205; NFR-08.

```mermaid
sequenceDiagram
    actor Student
    participant UI as Web UI
    participant API as Assignment API
    participant DB as Data Store
    Student->>UI: Edit / complete / request delete
    alt Delete requested
      UI-->>Student: Ask for confirmation
      Student->>UI: Confirm or cancel
    end
    opt Confirmed mutation
      UI->>API: PATCH or DELETE owned assignment
      API->>DB: Verify owner + apply valid change
      alt Validation fails or ID not owned
        DB-->>API: Reject; no modification
        API-->>UI: Error / access denied
      else Saved
        DB-->>API: Updated or deleted
        API-->>UI: Success response
      end
      UI-->>Student: Updated list or error
    end
```

### 6.4 UC5 / UC6 — Study plan, including REQUIRED FALLBACK SCENARIO

**Preconditions:** Authenticated user with assignment data and available study minutes. Missing required data generates field errors. If the provider times out or returns an invalid response, or the calculated confidence falls below 0.70, the planner returns a deterministic deadline-first order with a conspicuous notice. This is the mandatory failure/fallback scenario. **Supports:** FR-302, FR-401–409; NFR-03, NFR-07.

```mermaid
sequenceDiagram
    actor Student
    participant UI as Web UI
    participant API as Planning API
    participant Planner as Planner Service
    participant AI as External AI Provider
    Student->>UI: Request plan + available minutes
    UI->>API: POST /study-plans
    API->>Planner: Validate data + sanitize inputs
    alt Missing / invalid planning inputs
      Planner-->>API: Field-specific validation error
    else Inputs valid
      Planner->>AI: Request candidate (8s max)
      alt Timeout / provider error
        Planner->>Planner: Deterministic deadline-first plan
      else Candidate received
        AI-->>Planner: Proposed order / rationale
        Planner->>Planner: Validate, calculate confidence
        alt Confidence < 0.70 or invalid result
          Planner->>Planner: Deterministic deadline-first plan
        end
      end
      Planner-->>API: Safe plan + notice and source
    end
    API-->>UI: Result or validation message
    UI-->>Student: Explain suggested plan or fallback
```

## 7. Data Design — Diagram 5: ERD

**Question:** Which records exist, and how are they related? STUDENT_ACCOUNT owns ASSIGNMENT and STUDY_PLAN. A plan has multiple PLAN_ITEM rows, each referencing an owned assignment. IDs are unique primary keys, foreign keys enforce ownership/relations, and deletion policy must avoid orphan plan items. **Supports:** FR-101, FR-201–205, FR-501–502; NFR-05, NFR-08.

```mermaid
erDiagram
    STUDENT_ACCOUNT ||--o{ ASSIGNMENT : owns
    STUDENT_ACCOUNT ||--o{ STUDY_PLAN : requests
    STUDY_PLAN ||--o{ PLAN_ITEM : contains
    ASSIGNMENT ||--o{ PLAN_ITEM : referenced_by
    STUDENT_ACCOUNT {
      uuid id PK
      string email UK
      string password_hash
      datetime created_at
    }
    ASSIGNMENT {
      uuid id PK
      uuid owner_id FK
      string course
      string title
      date due_date
      int estimated_minutes
      string difficulty
      string status
      datetime created_at
      datetime updated_at
    }
    STUDY_PLAN {
      uuid id PK
      uuid owner_id FK
      int available_minutes
      decimal confidence
      string plan_source
      string notice
      datetime created_at
    }
    PLAN_ITEM {
      uuid id PK
      uuid study_plan_id FK
      uuid assignment_id FK
      int position
      int suggested_minutes
      string explanation
    }
```

**Important constraints and indexes:** `STUDENT_ACCOUNT.email` unique; `ASSIGNMENT(owner_id, due_date)` indexed for sorted dashboard queries; `ASSIGNMENT(owner_id, status)` for active filtering; `STUDY_PLAN(owner_id, created_at)` for latest plan lookup; `PLAN_ITEM(study_plan_id, position)` unique to preserve order. `estimated_minutes > 0`, `available_minutes > 0`, confidence within `[0,1]`, and `suggested_minutes >= 0`. Reject cross-account references; keep credentials hashed, never plaintext. The MVP does not require a separate course table or study-session tracking.

## 8. Deployment and DevOps — Diagram 6: Deployment

**Question:** Where do the parts run and how are they released? The proposed production topology has a static website, API runtime, managed relational database, planner boundary and an external AI provider. Git-based CI checks and builds a versioned artifact, exercises staging, then promotes an approved release. Secrets are supplied only at runtime through a dedicated store. **Supports:** FR-101, FR-407, FR-502; NFR-03–07.

```mermaid
flowchart TB
    subgraph Workstation[Developer Workstation]
      Source[Git repo / Mermaid sources]
    end
    subgraph CI[CI/CD Pipeline]
      Checks[Lint, unit tests, security checks]
      Build[Build versioned web/API artifacts]
    end
    subgraph Staging[Staging Environment]
      SW[Staging Web] --> SA[Staging API] --> SD[(Test Database)]
    end
    subgraph Production[Production Environment]
      W[Static Web Host] -->|TLS| A[API Runtime]
      A -->|TLS / credentials| D[(Managed Database)]
      A --> P[Planner Service]
      P -->|TLS| M[External Model API]
      S[Secrets Manager] -. runtime injection .-> A
      S -. runtime injection .-> P
    end
    Source --> Checks --> Build --> SW
    Build -->|Approval + release| W
```

**Release policy:** commit/PR -> lint + unit and security tests -> build -> staging integration tests -> approval -> production deployment. Separate staging and production credentials, use TLS, restrict DB network access, log without raw student assignment text, and maintain database backup/recovery procedures. Provider/cloud choice is provisional until implementation.

## 9. AI Feature Design — Diagram 7: AI Pipeline

**Question:** How does a study-planning request work, including failure handling? The proposed model is an external instruction-following LLM via a provider API (vendor selection pending). Input contains only required assignment metadata and available study minutes; the request forbids coursework answers and requires structured order, time allocations and brief explanations. Model output is untrusted until verified against known IDs and positive time budgets. The application derives/validates a confidence signal; model self-reported confidence alone is not treated as calibrated probability. A score below 0.70, timeout after eight seconds, invalid JSON, missing fields, or mismatched assignment IDs triggers a deterministic deadline-first fallback. **Supports:** FR-401–409, NFR-03, NFR-06–07.

```mermaid
flowchart TD
    A[Student requests plan] --> B[Validate available time and assignments]
    B --> C{Enough valid data?}
    C -- No --> E[Show required-field errors]
    C -- Yes --> D[Minimize data and build constrained planning prompt]
    D --> F[Call proposed LLM API; max 8 seconds]
    F --> G{Response in time and valid schema?}
    G -- No --> H[Deadline-first deterministic fallback]
    G -- Yes --> I[Validate IDs, allocations, explanations; derive confidence]
    I --> J{Confidence >= 0.70?}
    J -- No --> H
    J -- Yes --> K[Explainable suggested plan]
    H --> L[Display fallback notice and editable plan]
    K --> M[Display AI suggestion with non-authoritative notice]
    E --> N[Return to data entry]
```

**Deterministic fallback:** sort active assignments by due date ascending; break ties by greater difficulty, then stable ID; propose times within the student's budget without exceeding the available total. Display an explicit fallback banner and allow the student to change priorities. Do not send passwords, login tokens, emails, or unrelated profile information to the model. Do not use the feature to solve graded assignments. Display the notice that plans are suggestions, not decisions made on behalf of the student. The AI pathway is **planned**, not present in the current browser-only prototype.

## 10. Design Decisions

| Decision | Alternatives considered | Why chosen |
|---|---|---|
| Separate UI and API | All-browser-only system | Central authorization and cross-device persistence for finished MVP. |
| Relational data model | Browser storage; document database | Enforces owner relationships and predictable assignment queries. |
| Separate planner boundary | Embed provider logic in UI | Easier testing, timeout control and graceful degradation. |
| Structured AI responses + validator | Show raw model prose | Checks assignment IDs, budget and explanations before display. |
| Deadline-first fallback | Retry indefinitely; show no plan | Deterministic result meets usability and 8.0-second target. |
| Browser-local prototype first | Build entire cloud stack immediately | Delivers an early demo while deployment remains a future step. |

## 11. Milestone 2 Requirements Traceability Matrix

| Requirement ID | Diagrams | Implementing classes, tables or rule |
|---|---|---|
| FR-101 | Container, Sequence 1, Deployment | StudentAccount; STUDENT_ACCOUNT |
| FR-102 | Class, Deployment | StudentAccount |
| FR-201 | Class, Sequence 1, ERD | AssignmentService; ASSIGNMENT |
| FR-202 | Container, Sequence 2 | AssignmentService; ASSIGNMENT |
| FR-203 | Class, Sequence 3, State | AssignmentService; ASSIGNMENT |
| FR-204 | Class, Sequence 3, State | Assignment.status |
| FR-205 | Sequence 3, State | AssignmentService; ASSIGNMENT |
| FR-206 | Sequence 2, State | Assignment.dueDate/status |
| FR-301 | Sequence 2, AI Pipeline | PlannerService; ASSIGNMENT |
| FR-302 | Sequence 4, AI Pipeline | StudyPlanRequest; STUDY_PLAN |
| FR-401 | Sequence 4, AI Pipeline | PlannerService; PLAN_ITEM |
| FR-402 | Class, AI Pipeline | PlanItem.explanation |
| FR-403 | Class, AI Pipeline | StudyPlan.confidence |
| FR-404 | Sequence 4, AI Pipeline | PlannerService threshold |
| FR-405 | Sequence 4, AI Pipeline | PlannerService.deadlineFallback |
| FR-406 | Sequence 4, AI Pipeline | StudyPlanRequest.validate |
| FR-407 | Container, Sequence 4, AI Pipeline | PlannerService; AssignmentService |
| FR-408 | AI Pipeline, Deployment | Prompt constraints; PlannerService |
| FR-409 | Sequence 4, AI Pipeline | StudyPlan.notice |
| FR-501 | ERD, Container, Deployment | ASSIGNMENT; STUDENT_ACCOUNT |
| FR-502 | ERD, Sequence 1, Deployment | ASSIGNMENT.owner_id; access policy |
| NFR-01 | Container, Sequence 2 | Dashboard list read <= 2.0 s |
| NFR-02 | Sequence 1 | Create acknowledge <= 1.0 s |
| NFR-03 | Sequence 4, AI Pipeline | Plan or fallback <= 8.0 s |
| NFR-04 | Deployment, Sequence 1 | Authenticated API access |
| NFR-05 | ERD, Deployment | Owner-scope reads/writes |
| NFR-06 | AI Pipeline, Deployment | Exclude secrets and unrelated data |
| NFR-07 | Sequence 4, AI Pipeline | Timeout fallback, preserve data |
| NFR-08 | Sequence 3 | Validate before persistence |
| NFR-09 | Sequence 1 | Assignment add usability <= 60 s |
| NFR-10 | Sequence 1 | Specific validation errors |
| NFR-11 | Container | Responsive 360-1920 px |
| NFR-12 | Container | Keyboard focus and navigation |


## 12. Risks and Open Questions

| Risk / uncertainty | Impact | Mitigation / decision pending |
|---|---|---|
| Model delays or outages | Plans unavailable | Hard 8-second budget; deterministic fallback. |
| AI confidence is not calibrated | Misleading trust | Verify against constraints; do not equate LLM self-rating with probability. |
| Unauthorized data access | Student privacy breach | Owner-scoped API checks, authentication tests, audit checks. |
| Larger-than-expected scope | Incomplete MVP | Prioritize CRUD + persistence before AI integration. |
| Hosting cost and provider choice | Deployment delay | Keep architecture vendor-neutral until tested. |
| Deleting used assignments | Broken plan history | Choose cascade or soft-delete rule before database migration. |
| Team roster/roles | Milestone 1 specified 3–4 students | Confirm any additional members with instructor; do not invent teammates. |

**Open decisions:** Hosting provider, server technology, login method, data-retention/deletion policy, model vendor, and confidence-calibration method. These do not change approved Milestone 2 requirements until formally revised.

## 13. Team Contributions

| Member | Design deliverables |
|---|---|
| Rafael Ramirez | Requirements mapping, technical architecture, class/state/data design, sequence and AI/deployment design, report assembly. |
| Ricardo Jimenez | Presentation/demo planning, diagram review and documentation review; exact completed Milestone 3 edits to be confirmed by the team. |

**Submission actions:** Add the `.mmd` sources and this Markdown to the GitHub repository, verify GitHub Mermaid previews, then create the `milestone-3` tag and paste its actual URL on the title page. The tag and repository URL cannot be generated without the team repository.
