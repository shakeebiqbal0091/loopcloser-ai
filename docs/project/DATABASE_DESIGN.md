# Database Design — LoopCloser AI

**Document ID:** LCA-DOC-006  
**Version:** 1.3.0\
**Status:** Proposed logical model — not a migration or physical schema

## 1. Design principles

- PostgreSQL is the operational source of truth (ADR-005, confirmed by the project owner on 2026-12-16 in ADR-024).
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

### Database enforcement boundaries — M2b (as implemented)
Unlike the rest of this document, which describes the proposed logical model, this subsection is an implementation-status note: it describes what the implemented schema (migrations `0001`–`0004`, ADR-024, ADR-025, ADR-027) actually enforces. It records facts; it makes no new decision.

Two layers protect the data. The **application layer** (the FastAPI services, and later the MCP server, using the shared domain logic) enforces every business rule on every request. **PostgreSQL** independently enforces a smaller set of rules that hold even if a row is written directly with SQL. In the current architecture end users have no database credentials; they act only through the API. Direct database access means a database role or an operator with database credentials. In local development the application connects as `loopcloser`, the Docker Compose database role, which is a superuser and owns every table; separate database roles, and production role configuration, are not defined yet.

Under normal authorized use every change goes through the application, so the application-level checks below apply in full. The limitations matter only for direct database writes, and for future code that writes to the database without using the shared services.

**PostgreSQL-enforced protections** (verified against the models and migrations):
- **Same-workspace links.** Composite foreign keys that include `workspace_id` prevent cross-workspace references between commitments, commitment versions, review items, review decisions, commitment candidates, source items, Gmail connection records, Worker Runs and commitment source links. Since migration `0003`, a commitment version can reference only a review decision in its own workspace (`commitment_versions_review_decision_fkey` on `(review_decision_id, workspace_id)`, backed by the unique pair `review_decision_id_workspace`); a null decision reference remains allowed.
- **Review items.** Each has exactly one subject of the kind its type requires (`review_subject_matches_type`); at most one open commitment review per commitment (`one_open_commitment_review`); one review per candidate (`one_candidate_review_per_candidate`). Review items cannot be deleted, and their type, subject and workspace cannot change (`review_items_guard`).
- **Review decisions.** Checked on insert by `review_decisions_guard`: the deciding Actor must be a human Actor representing the named User; the outcome must be permitted for the review type; a resolved review cannot be decided again; each new decision must supersede the item's current one. Decisions cannot be updated or deleted.
- **Append-only history.** Commitment versions, review decisions, audit events and commitment source links reject `UPDATE` and `DELETE` (row-level triggers).
- **Candidates.** A candidate cannot be deleted or edited; its promotion link can be set once and never changed; a commitment can be the promotion target of at most one candidate.
- **Sign-in identities (migration `0004`, ADR-027 #4).** `user_identities` links an external sign-in, the token issuer plus subject (never email), to one User. Each issuer and subject pair is unique for ever (`identity_issuer_subject`); a User has at most one active identity (`one_active_identity_per_user`); blank values are refused. Rows cannot be deleted, and the only allowed change is setting `unlinked_at` once (`user_identities_guard`). `users.disabled_at` marks a disabled account; the API refuses a disabled User on every request.
- **Values.** CHECK constraints restrict statuses, review types, outcomes, priorities, deadline shapes, confidence ranges (0–1) and Actor kinds (a human Actor must represent a User).

**Application-level protections** (enforced by the shared services; not PostgreSQL security boundaries):
1. **Workspace membership.** The API checks, through the shared `authorized_workspace` service, that the requesting User is a member of the workspace before every read or change, and records each decision as that authenticated User. The service functions that change data receive an already-authorized workspace; they do not repeat the membership check. PostgreSQL checks only that a decision's Actor is a human Actor matching the named User; it does not check that the User is a member of the workspace. A direct database write could record a decision by a non-member.
2. **Status changes.** The services allow only the approved transitions, each with a new version, an audit event and any required review decision. PostgreSQL checks only that a commitment's status is one of the eight approved values. A direct `UPDATE` of `commitments.status` changes the status without a transition, version, audit event or decision.
3. **Review open/closed flag.** The services change `review_items.is_open` only by recording a review decision, and `review_items_guard` rejects other ordinary updates. The guard relies on a transaction setting that any database session can set itself, so a direct database write can still open or close a review item without a decision.
4. **`TRUNCATE`.** The append-only and guard triggers are row-level triggers on `UPDATE`, `DELETE` and `INSERT`; PostgreSQL does not fire them for `TRUNCATE`. The table owner, a superuser, or any role granted `TRUNCATE` can empty these tables, including history. A table owner or superuser can also disable or drop the triggers and constraints themselves. The test suite uses `TRUNCATE` only to reset the separate `loopcloser_test` database.
5. **Version-to-decision subject.** The services attach a decision only to versions of the commitment it concerns: the commitment under review for T3, T4 and completion, and the commitment created by the promotion for N4. The composite foreign key enforces only that the decision is in the same workspace, so a direct database write could make a version reference a decision about a different commitment in that workspace.

Consequently, the database alone provides only the guarantees listed under PostgreSQL-enforced protections; future code, including the MCP server and the Worker, cannot rely on it for more. The application-level protections hold only for writes made through the shared services, which is what the existing rule that the API and MCP server use the shared business rules and do not duplicate them (CLAUDE.md §15, binding rule 3) already provides.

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
| 1.2.0 | 2026-12-17 | §4: added "Database enforcement boundaries — M2b (as implemented)", separating PostgreSQL-enforced protections from application-level protections (final M2b audit, finding F1) |
| 1.2.1 | 2026-12-17 | §1 PostgreSQL wording updated: ADR-005 is confirmed (ADR-024) |
| 1.3.0 | 2026-12-18 | §4 enforcement note: sign-in identities and disabled accounts (migration `0004`, ADR-027) |
