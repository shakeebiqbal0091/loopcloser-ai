# Development Roadmap — LoopCloser AI

**Document ID:** LCA-DOC-008  
**Version:** 1.11.0\
**Status:** Proposed for owner review; milestone order approved by the project owner on 2026-12-14 (ADR-011)  
**Current milestone:** M2 — Backend and Database Foundation approved by the project owner 2026-12-18; M3 — Independent MCP Server not started and not authorized

## 1. Delivery approach

Build in small, testable milestones. Each milestone has an evidence-based completion gate. Do not start the next milestone merely because files or screens exist.

This document is the single authoritative source for milestone order. `CLAUDE.md` contains only a summary; if the two ever differ, this document governs. No milestone may be skipped, and no milestone starts without explicit owner approval.

## 2. Milestones

### M0 — Project Foundation (completed)
Delivered:
- Documentation review and Phase 0 review report.
- Dedicated Git repository and `.gitignore`.

Phase 0 questions on milestone order, baseline status, Gmail workspace ownership, completion authority, approval tools and Worker structure are resolved (ADR-011 to ADR-017). Deferred technical and operational decisions in `DECISIONS.md` are each resolved before the milestone that depends on them (ADR-018). The runtime baseline (ADR-019) and the data-model additions required for the M1 design (ADR-020) are approved; exact runtime versions and compatibility, and the finalized schema, are M1 deliverables.

### M1 — System Design (completed 2026-12-16, ADR-024)
Deliverables:
- Detailed domain model, including the data-model additions approved as design requirements (ADR-020).
- Commitment state-transition specification.
- Database schema and migration plan.
- Workspace isolation design.
- Shared domain-logic design (single home for business rules used by both API and MCP server).
- Authentication, authorization and service-identity design (API, MCP server, Worker, scheduler).
- API contracts.
- MCP tool, resource and prompt contracts.
- Idempotency and outbox design.
- Repository directory structure.
- Runtime version, support-window and compatibility verification for the approved baseline (ADR-019).

M1 design drafts are kept in `docs/design/`, separate from the governing documents in `docs/project/`. A draft is folded into the governing documents only after owner review and approval.

Exit gate: Owner reviews and approves the design. Application coding must not begin before M1 approval.

Completion (ADR-024): the domain model and the state-transition specification were delivered and approved. The other deliverables above are designed in the milestone where they are first required, as part of its implementation: schema and migrations, shared domain logic, API contracts and human authentication in M2; repository structure and runtime verification in M2a; MCP contracts and MCP client authentication in M3; Worker and scheduler service identities in M4 and M7; idempotency and outbox in the first milestone that needs retry-safe processing (at the latest M4). The workspace-isolation draft's open questions are settled when workspace transfers are built.

### M2 — Backend and Database Foundation
Deliverables:
- Project scaffolding per the approved structure.
- PostgreSQL (local development; ADR-005 confirmed) and migrations.
- Shared domain-logic package (lifecycle, validation, permission decisions).
- FastAPI domain API.
- Authentication and authorization.
- Server-side workspace isolation.
- Versioned commitment updates.
- Source/evidence records.
- Audit events.
- Backup/restore procedure.

Exit gate: Isolation, state transition, versioning and recovery tests pass.

Status: approved by the project owner on 2026-12-18. Evidence: the final M2 readiness review (2026-12-18): automated tests 376 passed, 0 failed; Alembic `0004` at head with no schema drift; live authentication and authorization checks 16 of 16 passed with a real Auth0 access token (owner-provided output). Comprises M2a, M2b and M2 human authentication (ADR-026, ADR-027).

#### M2a — Local walking skeleton (authorized 2026-12-16, ADR-024)
The first runnable slice of M2:
- Backend scaffolding (Python 3.12, uv, FastAPI, Pydantic, SQLAlchemy, Alembic).
- PostgreSQL in Docker Compose, local development only.
- Migrations for users, actors, workspaces, memberships, commitments, commitment versions, review items, review decisions and audit events.
- Shared domain package: the eight statuses, the approved transition table and actor rules, derived overdue.
- API: create a manual commitment, list a workspace's commitments, apply a status transition, read history.
- A strictly local development identity in place of real authentication.
- Unit and integration tests, including workspace isolation and human-only authority.

Not in M2a: frontend, MCP server, AI Worker, Gmail, Calendar, external actions, real authentication.

Exit check: the automated tests pass and the API runs locally. The M2 exit gate above still applies to M2 as a whole.

Status: implemented and committed locally on 2026-12-16 (159 tests passing).

#### M2b — Commitment Review Workflow (authorized 2026-12-16, approved 2026-12-17, ADR-025)
- Minimal Gmail connection, Source Item and Worker Run records (local provenance and test records only; no Gmail access).
- Commitment Candidates, recorded by the Worker actor only; candidate review: promote (N4), not a commitment, defer.
- Automatic capture (N1) under the D3 requirements, as Worker-only shared service functions with no public HTTP endpoint.
- Commitment review: confirm (T3), reject or cancel (T4), defer; T1 and T16 open the review (D2); T2-b and C1 same-action paths.
- Workspace-scoped review queue and the human-facing API for the above.
- Database constraints for review subjects, workspace integrity, single promotion and one open commitment review.

Not in M2b: MCP, AI Worker, Gmail API or OAuth, Calendar, frontend, scheduled automation, production authentication, Stage 8 repeat-safety.

Exit check: the full automated test suite passes and the review workflow runs locally.

### M3 — Independent MCP Server
Deliverables:
- Server skeleton, configuration and independent deployment setup.
- Authentication and authorization.
- Initial tools, resources and prompts built on the M2 shared domain logic (no duplicated business rules).
- Pydantic schemas.
- Error model and audit integration.
- Inspector and automated protocol tests.

Exit gate: Independent MCP client connects; unauthorized access and invalid operations are rejected; the server runs without the dashboard or API process.

### M4 — AI Worker
Deliverables:
- MCP client connection and discovery (through a real MCP client connection).
- Commitment extraction pipeline.
- Classification and review routing.
- Provider abstraction for LLM.
- Persistent application memory.
- Structured Worker run history.

Exit gate: Seeded test sources produce traceable candidates through the MCP server with no unsupported facts.

### M5 — Frontend Dashboard
Deliverables:
- Authentication UI.
- Workspace switcher.
- Commitment inbox and detail.
- Human review queue.
- Evidence and history views.
- Manual commitment management.
- User preferences.

Exit gate: A user can complete the core review and commitment-management workflow without developer tools.

### M6 — Gmail and Calendar Read-only Integrations
Deliverables:
- Gmail OAuth read-only connection.
- Calendar read-only connection.
- Source synchronization.
- Provider ID deduplication.
- Disconnect/revocation handling.
- Integration status view in the dashboard.

Exit gate: No mailbox or calendar modification occurs in integration tests.

### M7 — Monitoring and Automation
Deliverables:
- Scheduler process.
- Deadline monitoring.
- Daily and weekly summaries, with a reports view in the dashboard.
- Reminder records.
- Follow-up preparation.
- Completion-verification support.
- Retry, idempotency and failed-job handling.
- All automation respects the Authority Envelope and approval requirements.

Exit gate: Jobs survive restart, do not duplicate records or notifications, and never perform an unapproved action.

### M8 — Production and Cloud Deployment
Deliverables:
- Cloud deployment.
- TLS, secret management and environment separation.
- Monitoring and alerting.
- Security review.
- Backup/restore evidence.
- End-to-end test report.
- User documentation.

Exit gate: Security and operational acceptance criteria pass.

## 3. Test strategy

### Unit tests
- Extraction parsing and normalization.
- Deadline resolution.
- Lifecycle transitions.
- Duplicate keys.
- Permission decisions.
- Approval payload hashing (when external-action approvals are introduced; deferred from MVP, ADR-015).
- Timezone conversions.

### Integration tests
- PostgreSQL constraints and transactions.
- MCP tool calls.
- Gmail/Calendar adapter scopes.
- Scheduler idempotency.
- LLM provider failure and timeout behavior.

### Security tests
- Cross-workspace access.
- Missing/expired/revoked authentication.
- Prompt injection.
- Approval replay (when external-action approvals are introduced; deferred from MVP, ADR-015).
- Payload mutation after approval (when external-action approvals are introduced; deferred from MVP, ADR-015).
- Sensitive log redaction.
- Unauthorized MCP origins.

### End-to-end tests
- Email → candidate → review → confirmed commitment.
- Manual commitment → reminder → completion evidence.
- Calendar context → conflict suggestion.
- Overdue commitment → report.
- Disconnect integration → subsequent calls denied.

## 4. MVP acceptance criteria

1. Personal and Professional workspaces exist and are isolated.
2. Manual commitments can be created and tracked.
3. Gmail is read-only.
4. Calendar is read-only.
5. Source-derived commitments preserve provenance.
6. Uncertain extraction enters review.
7. Duplicate ingestion is idempotent.
8. Commitment changes are versioned.
9. Completion requires explicit confirmation by an authorized human user; evidence supports but never replaces it (ADR-014).
10. MCP tools, resources and prompts are independently usable.
11. MCP authorization is enforced server-side.
12. Scheduler runs without an active chat session.
13. Daily and weekly reports are traceable to records.
14. Follow-up preparation does not send messages.
15. Backup and restore are demonstrated.
16. Security acceptance gates pass.

## 5. Release gates

- No production secrets in repository.
- No broad Gmail write scopes.
- No external action without approved scope and explicit approval.
- No cross-workspace data exposure.
- No critical/high unresolved security issue.
- No claim of completion without evidence.
- No unbounded retries for side effects.
- Documentation and runbooks updated.

## 6. Current status

M0 and M1 are completed (M1 approved 2026-12-16, ADR-024). M2a — local walking skeleton is implemented and committed locally. M2b — Commitment Review Workflow is implemented and approved by the project owner (2026-12-17, ADR-025). M2 human authentication (Auth0 access-token validation, owner-run provisioning and identity linking, account disabling; ADR-026, ADR-027) is implemented and verified with real Google sign-in through the owner's Auth0 development tenant; the existing development User was linked by the owner-run command. M2 — Backend and Database Foundation as a whole was approved by the project owner on 2026-12-18, on the basis of the final M2 readiness review (2026-12-18): automated tests 376 passed, 0 failed; Alembic `0004` at head with no schema drift; live authentication and authorization checks 16 of 16 passed with a real Auth0 access token (owner-provided output). The M2 authentication work is not yet committed. M2 approval does not authorize M3–M8: none is started, and each needs explicit owner approval.

## 7. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-14 | Milestone order revised (ADR-011) |
| 1.2.0 | 2026-12-14 | §4 acceptance criterion 9 aligned with completion authority (ADR-014) |
| 1.3.0 | 2026-12-15 | §3 approval test items qualified as deferred from MVP (ADR-015) |
| 1.4.0 | 2026-12-15 | §2 M0 open-questions statement updated (ADR-011 to ADR-018) |
| 1.5.0 | 2026-12-15 | §2 M0 statement records Phase 0 Questions 8 and 10; M1 domain-model and runtime-verification deliverables (ADR-019, ADR-020) |
| 1.6.0 | 2026-12-15 | M1 status in progress (authorized 2026-12-15 for design work only); `docs/design/` draft rule added; M2 PostgreSQL deliverable marked subject to ADR-005 |
| 1.7.0 | 2026-12-16 | M1 completed; remaining M1 deliverables mapped to the milestones that first need them; M2a local walking skeleton added and authorized; ADR-005 confirmed (ADR-024) |
| 1.8.0 | 2026-12-16 | M2a recorded as committed locally; M2b Commitment Review Workflow added and authorized (ADR-025) |
| 1.9.0 | 2026-12-17 | M2b approved by the project owner |
| 1.10.0 | 2026-12-18 | M2 human authentication recorded as implemented locally, awaiting M2 exit-gate review |
| 1.11.0 | 2026-12-18 | M2 — Backend and Database Foundation approved by the project owner; live Auth0 sign-in verified |
