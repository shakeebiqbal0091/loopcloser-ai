# Development Roadmap — LoopCloser AI

**Document ID:** LCA-DOC-008  
**Version:** 1.0.0  
**Status:** Proposed for owner review  
**Current phase:** Documentation and contract review

## 1. Delivery approach

Build in small, testable milestones. Each milestone has an evidence-based completion gate. Do not start the next milestone merely because files or screens exist.

## 2. Milestones

### M0 — Project foundation
Deliverables:
- Approved Project Brief.
- Approved Authority Envelope.
- Approved Review Contract.
- Approved MCP requirements.
- Approved architecture and security baseline.
- Versioned decision log.

Exit gate: Owner approves the contract set and unresolved blockers are identified.

### M1 — Domain and data design
Deliverables:
- Detailed domain model.
- Commitment state-transition specification.
- Database schema and migration plan.
- Workspace isolation design.
- API contracts.
- Idempotency and outbox design.

Exit gate: Data relationships, invariants and security boundaries reviewed.

### M2 — Independent MCP server
Deliverables:
- Server skeleton and configuration.
- Authentication/authorization design implemented.
- Initial tools, resources and prompts.
- Pydantic schemas.
- Error model and audit integration.
- Inspector and automated protocol tests.

Exit gate: Independent MCP client connects; unauthorized access and invalid operations are rejected.

### M3 — Core API and Worker
Deliverables:
- FastAPI domain API.
- MCP client connection and discovery.
- Commitment extraction pipeline.
- Review routing.
- Provider abstraction for LLM.
- Structured Worker run history.

Exit gate: Seeded test sources produce traceable candidates with no unsupported facts.

### M4 — Persistence and workspace isolation
Deliverables:
- PostgreSQL implementation.
- Versioned commitment updates.
- Source/evidence records.
- Workspace authorization.
- Audit events.
- Backup/restore procedure.

Exit gate: Isolation, state transition, versioning and recovery tests pass.

### M5 — Read-only integrations
Deliverables:
- Gmail OAuth read-only connection.
- Calendar read-only connection.
- Source synchronization.
- Provider ID deduplication.
- Disconnect/revocation handling.

Exit gate: No mailbox or calendar modification occurs in integration tests.

### M6 — Proactive automation
Deliverables:
- Scheduler process.
- Deadline monitoring.
- Daily and weekly summaries.
- Reminder records.
- Retry, idempotency and failed-job handling.

Exit gate: Jobs survive restart and do not duplicate records or notifications.

### M7 — Dashboard
Deliverables:
- Workspace switcher.
- Commitment inbox and detail.
- Review queue.
- Evidence and history views.
- Reports.
- Integration status.
- User preferences.

Exit gate: A user can complete the core workflow without developer tools.

### M8 — Production readiness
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
- Approval payload hashing.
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
- Approval replay.
- Payload mutation after approval.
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
9. Completion requires user confirmation or evidence.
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

All milestones M1–M8 are not started. M0 is in document review. No code or infrastructure has been created by this document package.
