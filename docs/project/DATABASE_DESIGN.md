# Database Design — LoopCloser AI

**Document ID:** LCA-DOC-006  
**Version:** 1.1.0  
**Status:** Proposed logical model — not a migration or physical schema

## 1. Design principles

- PostgreSQL is the proposed operational source of truth (ADR-005, Proposed).
- Every tenant-owned record is scoped to a workspace.
- Personal and Professional workspaces are separate data boundaries.
- Important changes are versioned and audited.
- Provider identifiers are stored for deduplication and traceability.
- Secrets are not stored as plaintext in ordinary tables.
- Historical records are not silently deleted.

## 2. Proposed entities

| Entity | Important fields / purpose |
|---|---|
| `users` | User identity and account status |
| `workspaces` | Workspace ID, name, type, timezone, owner |
| `workspace_members` | User-to-workspace role and status |
| `integration_connections` | Provider, workspace, scopes, connection status, secret reference |
| `sources` | Provider, external ID, source type, timestamp, metadata |
| `commitments` | Current operational state and workspace |
| `commitment_versions` | Immutable snapshots of material changes |
| `commitment_source_links` | Many-to-many relationship between commitments and sources |
| `evidence` | Completion or review evidence references |
| `reminders` | Reminder schedule and delivery state |
| `approvals` | Action description, payload hash, actor, decision, expiry |
| `policies` | Versioned authority/review policy metadata and content reference |
| `audit_logs` | Append-only significant operation history |
| `worker_runs` | Execution ID, workflow, outcome, model/provider metadata |
| `memory_records` | Scoped user/workspace preference and contextual facts |
| `scheduled_jobs` | Job type, workspace, due time, idempotency key, state |
| `outbox_events` | Reliable dispatch of internal events/jobs |

## 3. Relationships

```mermaid
erDiagram
    USERS ||--o{ WORKSPACE_MEMBERS : joins
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : contains
    WORKSPACES ||--o{ COMMITMENTS : owns
    WORKSPACES ||--o{ SOURCES : scopes
    WORKSPACES ||--o{ INTEGRATION_CONNECTIONS : connects
    COMMITMENTS ||--o{ COMMITMENT_VERSIONS : versions
    COMMITMENTS }o--o{ SOURCES : references
    COMMITMENTS ||--o{ EVIDENCE : supported_by
    COMMITMENTS ||--o{ REMINDERS : schedules
    WORKSPACES ||--o{ APPROVALS : scopes
    WORKSPACES ||--o{ AUDIT_LOGS : records
    WORKSPACES ||--o{ MEMORY_RECORDS : stores
    WORKSPACES ||--o{ SCHEDULED_JOBS : schedules
```

## 4. Important constraints

### Workspace integrity
- Every workspace-owned row includes `workspace_id`.
- Foreign keys should include workspace identity where needed to prevent cross-workspace references.
- All API and MCP queries must enforce authorization.
- PostgreSQL row-level security may be added as defense in depth.

### Source idempotency
Use a uniqueness constraint such as `(workspace_id, provider, external_id)` for source identity, adjusted if a provider/account namespace is required. Reprocessing the same source must not create a second source record.

### Commitment versions
Every material update creates a version record with:
- Commitment ID.
- Version number.
- Snapshot or changed fields.
- Actor.
- Timestamp.
- Reason.
- Related source/evidence where relevant.

### Audit logs
Audit records are append-only for application roles. No ordinary Worker tool may update or delete historical audit entries.

### Approvals
Approval records must bind to:
- User and workspace.
- Action type.
- Target account/resource.
- Canonical payload hash.
- Decision.
- Created and expiry timestamps.
- Execution status and provider reference, if applicable.

MVP does not enable external Gmail/Calendar writes.

## 5. Commitment fields

Recommended logical fields:
- ID.
- Workspace ID.
- Title and description.
- Owner reference or unresolved owner.
- Priority.
- Lifecycle status.
- Deadline instant in UTC, nullable.
- Original deadline text.
- Deadline timezone.
- Deadline basis.
- Confidence and review state.
- Current version.
- Created/updated timestamps.
- Created/updated actor.

Do not use one overloaded JSON blob for all core searchable fields. JSONB may hold provider-specific metadata or flexible extraction details.

## 6. Memory model

Separate:
1. Operational records — commitments, source, evidence, status, approvals.
2. User/workspace preferences — timezone, reminder preference, preferred follow-up tone.
3. Workflow context — temporary state with an explicit expiry.

Memory must have provenance, scope, timestamps and correction/deletion rules. A memory record must not silently override a current user instruction or a governing policy.

## 7. Retention and deletion

Retention periods are an open policy decision. Before production, define:
- Source metadata retention.
- Source excerpt retention.
- Audit retention.
- User-requested account deletion process.
- Legal/contractual retention exceptions.
- Backup retention and deletion propagation.

A user-facing delete operation must not be implemented until its impact on audit, legal retention and linked evidence is specified. Preserve history by default.

## 8. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-15 | §1 PostgreSQL wording marked as proposed (ADR-005 remains Proposed) |
