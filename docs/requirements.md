# StudyTrack Final Requirements Specification

**Baseline:** Milestone 2 SRS, unchanged IDs; statuses updated in `docs/testing.md`.

## Changes recorded since Milestone 2

- **FR-401/403/404 (implementation refinement):** Local ML classification trained on synthetic examples is the default planner; optional external LLM requires opt-in. This reduces cost and prevents mandatory sharing of student text.
- **FR-404/405:** The 0.70 gate now applies to the local model as well as the optional external provider; local probabilities are not calibrated and must not be described as medical or educational certainty.
- **State model:** In Progress remains a design-only state, not implemented as a persistent column. The functional requirement tracks open/completed.
- **Cloud/CI:** The deployment uses CI-built Docker images in GitHub Container Registry, a Railway web service, and managed PostgreSQL.

## Milestone 2 requirements (original text)

# StudyTrack Software Requirements Specification (SRS)

**Course:** COMP 425  
**Milestone:** 2 - Requirements Specification  
**Team:** Rafael Ramirez and Ricardo Jimenez  
**Date:** October 2, 2026

## 1. Introduction & System Scope

### 1.1 Purpose and Boundaries

StudyTrack is a student-focused coursework planning system intended to help a student record assignments, understand upcoming workload, and receive planning assistance about what to work on next. The SRS defines required system behavior and quality constraints only. It does not prescribe a particular database, framework, programming language, AI provider, or code structure.

### 1.2 High-Level Goals

- Give students one place to record and review active coursework.
- Make due dates, estimated work time, and assignment difficulty visible together.
- Support assignment completion and maintenance as plans change.
- Provide AI-assisted study ordering while clearly handling uncertainty and AI unavailability.
- Protect each student user’s assignment information from other users.

### 1.3 In Scope (MVP)

- Student account access and session ending.
- Create, view, edit, complete, and delete assignments.
- Dashboard of active and overdue assignments.
- Assignment fields: course, assignment name, due date, estimated work time, and difficulty.
- Student-provided available study time.
- AI-assisted study ordering and time-allocation suggestions.
- Confidence value, explanation, and low-confidence fallback behavior for AI recommendations.
- Non-AI fallback ordering when AI is unavailable.

### 1.4 Out of Scope

- Completing homework, writing papers, solving graded problems, or generating answers to coursework.
- Direct integration with institutional learning-management systems for the MVP.
- Automatic extraction of assignments from email, documents, or course websites.
- Calendar synchronization, push notifications, social features, and group study features.
- Instructor or parent dashboards.
- Predicting grades or evaluating academic performance.

## 2. User Roles

### 2.1 Student User
The primary actor. A Student User records, reviews, updates, and completes assignments; provides available study time; and requests study-planning recommendations.

### 2.2 System Administrator
A secondary operational actor responsible for service availability and privacy/security administration. The MVP does not require a student-facing administrative dashboard.

## 3. Functional Requirements

- **FR-101 - Account and Access:** The system shall allow a student user to create and access a personal StudyTrack account using a unique login identity.
- **FR-102 - Account and Access:** The system shall allow a student user to end an authenticated session.
- **FR-201 - Assignment Management:** The system shall allow a student user to create an assignment with a course, assignment name, due date, estimated work time, and difficulty level.
- **FR-202 - Assignment Management:** The system shall allow a student user to view all active assignments in a single dashboard.
- **FR-203 - Assignment Management:** The system shall allow a student user to edit an existing assignment.
- **FR-204 - Assignment Management:** The system shall allow a student user to mark an assignment as completed.
- **FR-205 - Assignment Management:** The system shall allow a student user to delete an assignment after an explicit confirmation step.
- **FR-206 - Assignment Management:** The system shall identify assignments whose due dates have passed and visually distinguish them from assignments that are not overdue.
- **FR-301 - Planning and Prioritization:** The system shall present active assignments in an order that communicates which work requires attention first.
- **FR-302 - Planning and Prioritization:** The system shall allow the student user to provide the amount of study time currently available for planning.
- **FR-401 - AI Study Planner:** The system shall generate a suggested study order using assignment due date, estimated work time, difficulty, completion status, and the student user’s available study time.
- **FR-402 - AI Study Planner:** The system shall provide a brief explanation for each AI-generated priority recommendation so that the student can understand the factors influencing the suggestion.
- **FR-403 - AI Study Planner:** The system shall associate each generated study-plan recommendation with a confidence value from 0.00 to 1.00.
- **FR-404 - AI Study Planner:** The system shall treat an AI recommendation as high confidence when its confidence value is greater than or equal to 0.70.
- **FR-405 - AI Study Planner:** The system shall not present a recommendation as authoritative when its confidence value is below 0.70 and shall instead fall back to a deterministic deadline-first ordering while informing the user that AI confidence was low.
- **FR-406 - AI Study Planner:** The system shall request missing assignment information when the missing information prevents a reliable recommendation.
- **FR-407 - AI Study Planner:** The system shall continue to provide basic assignment viewing and deadline ordering when the AI planning capability is unavailable or times out.
- **FR-408 - AI Study Planner:** The system shall not use assignment titles or course information to generate answers to coursework questions; the AI feature shall be limited to planning, prioritization, and time-allocation assistance.
- **FR-409 - AI Study Planner:** The system shall display a notice that AI study recommendations are suggestions and may be adjusted by the student user.
- **FR-501 - Data Handling:** The system shall preserve a student user’s assignment information between normal application sessions until the user edits or deletes that information.
- **FR-502 - Data Handling:** The system shall prevent one student user from viewing or modifying another student user’s assignment information.

## 4. User Stories & Acceptance Criteria

### US-01
**User Story:** As a Student User, I want to add an assignment with its important details, so that I can keep my coursework in one place.

**Positive path**
```gherkin
Given I am signed in and the assignment form is open, When I enter a course, assignment name, valid due date, estimated work time, and difficulty and submit, Then the assignment shall appear in my active assignment list.
```

**Negative path**
```gherkin
Given I am entering a new assignment, When I omit a required field and submit, Then the system shall not create the assignment and shall identify each missing required field.
```

### US-02
**User Story:** As a Student User, I want to view my upcoming assignments on one dashboard, so that I can quickly understand what work is approaching.

**Positive path**
```gherkin
Given I have active assignments, When I open the dashboard, Then the system shall display my active assignments with course, title, due date, estimated work time, difficulty, and status.
```

**Negative path**
```gherkin
Given I have no active assignments, When I open the dashboard, Then the system shall display an empty-state message rather than an error or fabricated assignment.
```

### US-03
**User Story:** As a Student User, I want to edit, complete, or delete an assignment, so that my planner stays accurate as my coursework changes.

**Positive path**
```gherkin
Given an assignment exists in my account, When I change valid assignment details and save, Then the system shall display the updated values without creating a duplicate assignment.
```

**Negative path**
```gherkin
Given an assignment exists in my account, When I choose delete but do not confirm the deletion, Then the assignment shall remain unchanged.
```

### US-04
**User Story:** As a Student User, I want to request a suggested study order, so that I can decide what to work on first.

**Positive path**
```gherkin
Given I have at least two active assignments with required planning data and AI confidence is at least 0.70, When I request a study plan, Then the system shall present an ordered recommendation with a short explanation for each item.
```

**Negative path**
```gherkin
Given the AI confidence value is below 0.70, When I request a study plan, Then the system shall identify the recommendation as low confidence and present the deadline-first fallback ordering instead of presenting the AI output as authoritative.
```

### US-05
**User Story:** As a Student User, I want to enter how much study time I have available, so that the suggested plan can fit the time I actually have.

**Positive path**
```gherkin
Given I am requesting a study plan, When I enter a valid available study time greater than zero, Then the system shall consider that value when presenting suggested time allocation.
```

**Negative path**
```gherkin
Given I am requesting a study plan, When I enter zero, a negative value, or a non-numeric duration, Then the system shall reject the value and request a valid available study time.
```

### US-06
**User Story:** As a Student User, I want to continue using my planner when the AI service is unavailable, so that I am not blocked from managing coursework.

**Positive path**
```gherkin
Given the AI planning capability is unavailable, When I open the dashboard or manage assignments, Then those non-AI features shall remain available.
```

**Negative path**
```gherkin
Given an AI request exceeds 8.0 seconds, When the timeout threshold is reached, Then the system shall stop waiting for the AI result, preserve all assignment data, and show the deadline-first fallback plan with an availability notice.
```

### US-07
**User Story:** As a Student User, I want to keep my coursework private, so that other users cannot see or change my academic planning information.

**Positive path**
```gherkin
Given I am authenticated, When I access my assignments, Then the system shall show only records associated with my account.
```

**Negative path**
```gherkin
Given I am not authenticated or attempt to access another account’s assignment, When the request is made, Then the system shall deny access and shall not disclose the assignment contents.
```

## 5. Non-Functional Requirements

- **NFR-01 - Performance:** The dashboard shall display the user’s active assignment list within 2.0 seconds for an account containing up to 500 assignments under normal operating conditions.
- **NFR-02 - Performance:** After valid assignment data is submitted, the system shall acknowledge the action within 1.0 second under normal operating conditions.
- **NFR-03 - Performance:** An AI study-plan request shall return a recommendation or a fallback response within 8.0 seconds.
- **NFR-04 - Security & Privacy:** The system shall require authentication before displaying personal assignment information.
- **NFR-05 - Security & Privacy:** The system shall ensure that assignment records are accessible only to the authenticated account that owns them.
- **NFR-06 - Security & Privacy:** The system shall not include student passwords, authentication secrets, or unrelated private profile information in AI planning requests.
- **NFR-07 - Reliability & Fault Tolerance:** If the AI planning capability fails or exceeds the 8.0-second response limit, the system shall preserve the user’s assignment data and display a non-AI deadline-first fallback plan.
- **NFR-08 - Reliability & Fault Tolerance:** The system shall prevent loss of a previously saved assignment when a later edit fails validation.
- **NFR-09 - Usability:** A first-time student user shall be able to add an assignment containing all required fields in no more than 60 seconds without external instructions during usability testing.
- **NFR-10 - Usability:** All required assignment fields shall have visible labels, and validation messages shall identify the specific field that needs correction.
- **NFR-11 - Usability:** The primary dashboard and assignment-entry workflow shall remain usable at viewport widths from 360 pixels through 1920 pixels without horizontal scrolling.
- **NFR-12 - Accessibility:** Interactive controls shall be keyboard reachable and shall expose a visible focus state.

## 6. Requirements Diagrams (Mermaid.js)

### 6.1 Use Case Diagram

```mermaid
flowchart LR
    Student[Student User]
    Admin[System Administrator]
    UC1((UC1 Access Account))
    UC2((UC2 Create Assignment))
    UC3((UC3 View Dashboard))
    UC4((UC4 Maintain Assignment))
    UC5((UC5 Request Study Plan))
    UC6((UC6 Receive AI Fallback))
    UC7((UC7 Protect Personal Data))

    Student --> UC1
    Student --> UC2
    Student --> UC3
    Student --> UC4
    Student --> UC5
    Student --> UC6
    Student --> UC7
    Admin -. service oversight only .-> UC7
```

### 6.2 User Journey / AI Confidence Flow

```mermaid
flowchart TD
    A[Student opens StudyTrack] --> B{Authenticated?}
    B -- No --> C[Authenticate]
    C --> D[Open dashboard]
    B -- Yes --> D
    D --> E[Review active assignments]
    E --> F{Need to add or update work?}
    F -- Yes --> G[Enter or revise assignment details]
    G --> H{Required data valid?}
    H -- No --> I[Show field-specific validation]
    I --> G
    H -- Yes --> J[Save assignment]
    J --> E
    F -- No --> K{Request study plan?}
    K -- No --> L[Continue normal assignment management]
    K -- Yes --> M[Enter available study time]
    M --> N{AI available within 8 seconds?}
    N -- No --> O[Show deadline-first fallback plan]
    N -- Yes --> P[Generate recommendation + confidence]
    P --> Q{Confidence >= 0.70?}
    Q -- Yes --> R[Show explained AI study order]
    Q -- No --> O
    O --> S[User adjusts plan as needed]
    R --> S
```

## 7. Requirements Traceability Matrix (RTM)

| Use Case | Functional Requirements | Non-Functional Requirements | User Stories |
|---|---|---|---|
| UC1 | FR-101, FR-102 | NFR-04 | US-07 |
| UC2 | FR-201, FR-501 | NFR-02, NFR-09, NFR-10 | US-01 |
| UC3 | FR-202, FR-206, FR-301 | NFR-01, NFR-11 | US-02 |
| UC4 | FR-203, FR-204, FR-205, FR-501 | NFR-08, NFR-10 | US-03 |
| UC5 | FR-302, FR-401, FR-402, FR-403, FR-404, FR-409 | NFR-03 | US-04, US-05 |
| UC6 | FR-405, FR-406, FR-407 | NFR-03, NFR-07 | US-04, US-06 |
| UC7 | FR-408, FR-502 | NFR-04, NFR-05, NFR-06 | US-07 |

### Use Case Definitions

- **UC1 - Access Account:** Student authenticates and ends sessions.
- **UC2 - Create Assignment:** Student records a new assignment.
- **UC3 - View Dashboard:** Student reviews active, upcoming, and overdue coursework.
- **UC4 - Maintain Assignment:** Student edits, completes, or deletes an existing assignment.
- **UC5 - Request Study Plan:** Student provides available study time and requests AI planning assistance.
- **UC6 - Receive AI Fallback:** System responds safely when confidence is low, data is missing, or AI is unavailable.
- **UC7 - Protect Personal Data:** System restricts assignment access to the owning account and limits AI data exposure.
