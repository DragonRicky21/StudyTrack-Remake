# Current final-design Mermaid diagrams

These are the **current** StudyTrack diagrams for Milestones 5 and 6. Open [`../design.md`](../design.md) on GitHub to see them rendered in Markdown. The separate `.mmd` files can be edited directly.

- `01_container.mmd` — container architecture
- `02_class_domain.mmd`, `02_class_api.mmd`, `02_class_planning.mmd` — classes organized by package
- `03_seq_create.mmd`, `03_seq_edit_delete.mmd`, `03_seq_ai_local.mmd`, `03_seq_ai_fallback.mmd` — true `sequenceDiagram`s with lifelines, participants, and `alt` branches
- `04_state.mmd` — assignment state model (In Progress conceptual, not persisted)
- `05_erd.mmd` — final implemented PostgreSQL/SQLite data schema
- `06_deployment.mmd` — GHCR image release, Railway web service and PostgreSQL deployment
- `07_ai_pipeline.mmd` — synthetic-trained local ML, opt-in external LLM, confidence fallback

Older Milestone 4 sources are archived under `docs/milestone-4/legacy-diagrams/`, not used by the final documentation.
