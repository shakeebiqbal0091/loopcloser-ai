# Project Brief — LoopCloser AI

**Document ID:** LCA-DOC-001  
**Version:** 1.4.0  
**Status:** Proposed for owner review  
**Owner:** Project owner  
**Product name:** LoopCloser AI  
**Product description:** Personal & Professional Commitment Management Worker

## 1. Executive summary

LoopCloser AI is an AI Worker that helps an individual reliably manage commitments across personal and professional responsibilities. It captures potential commitments from authorized sources, identifies the responsible person and deadline where supported by evidence, stores the commitment with source provenance, monitors its status, prepares reminders and follow-ups, and supports completion verification with recorded evidence.

The product has two logically separated workspaces:

- **Personal:** personal responsibilities, education, appointments, subscriptions and individual commitments.
- **Professional:** client promises, project deliverables, work email, meetings and business follow-ups.

The same application and automation engine serve both workspaces. Data, permissions, source connections, policies and histories must remain isolated by workspace.

## 2. Problem statement

Responsibilities are distributed across email, calendars, documents, conversations and memory. Users can overlook a promise, misunderstand a deadline, forget to follow up, or lose the evidence explaining why a task exists. Conventional task managers generally depend on manual entry and manual follow-through.

LoopCloser aims to reduce this coordination burden without pretending that uncertain AI extraction is fact or allowing an agent to perform consequential actions without authorization.

## 3. Mission and desired outcome

**Mission:** Help users close the loop on commitments by capturing them, preserving context, monitoring progress and supporting appropriate follow-through.

A successful user journey:

1. A user authorizes a source connection.
2. The Worker detects a possible commitment in a source or receives a manual entry.
3. The Worker extracts structured details and links the original source.
4. The system validates ambiguity, duplicates, workspace and policy.
5. The commitment is saved in the appropriate state.
6. The scheduler monitors due dates and relevant changes.
7. The Worker prepares reminders or follow-up text within its authority.
8. The user reviews external actions where required.
9. Completion is recorded with evidence and a history of changes.

## 4. Target users

### Initial user

An individual managing both personal and professional commitments.

### Secondary user profiles

- Freelancer coordinating client requests and deliverables.
- Professional coordinating meetings, promises and follow-ups.
- Student managing assignment deadlines and administrative responsibilities.
- Small business operator tracking recurring operational commitments.

The first release is personal-first and single-user oriented, but its data model should support multiple users and workspace membership later.

## 5. Product principles

1. Evidence before assertion.
2. Human authority over consequential actions.
3. Separate personal and professional contexts.
4. Preserve history; do not silently overwrite.
5. Explicitly represent uncertainty.
6. Least-privilege integrations.
7. Proactive monitoring without requiring an active chat session.
8. Every significant action is auditable.
9. Reliable structured records are the source of truth, not LLM conversational memory.
10. A failure must not be misrepresented as success.

## 6. Scope

### MVP — included

- User authentication and workspace selection.
- Personal and Professional workspaces.
- Manual commitment creation.
- Gmail read-only integration.
- Google Calendar read-only integration.
- AI-assisted commitment extraction.
- Source references and evidence metadata.
- Duplicate detection and review workflow.
- Commitment lifecycle and version history.
- Deadline and timezone handling.
- Persistent operational memory.
- Basic long-term preference memory, with user visibility and controls.
- Daily and weekly summaries.
- Scheduled monitoring and overdue detection.
- Follow-up text preparation inside LoopCloser.
- Dedicated MCP server with tools, resources and prompts.
- MCP client in the Worker.
- Next.js dashboard.
- Audit trail, tests, cloud deployment and operational monitoring.

### Explicitly excluded from MVP

- Sending Gmail messages.
- Modifying, deleting, labelling, archiving or marking Gmail messages read.
- Creating, editing or deleting Google Calendar events.
- WhatsApp, Instagram, Facebook, LinkedIn, Upwork or Fiverr integrations.
- Payments, purchases or financial transactions.
- Autonomous commitments on behalf of the user.
- Multi-tenant public SaaS onboarding and billing.
- General-purpose browser automation.
- Automatic deletion or silent archival of records.
- Vector database as a mandatory dependency.
- Multi-agent orchestration unless a demonstrated requirement justifies it.

### Future candidates

- Approved Gmail draft creation or sending, only after a separate scope and OAuth review.
- Approved Calendar event creation.
- Additional messaging integrations through supported official APIs.
- Team workspaces and organization administration.
- Mobile notifications.
- Advanced semantic retrieval and optional vector search.
- Customer-facing hosted MCP access.
- External-action approval records and tools (deferred from MVP; ADR-015).

## 7. Functional requirements

### FR-01 Workspace management
The user can create and select Personal and Professional workspaces. Every commitment, source, approval, memory record and report is scoped to a workspace.

### FR-02 Manual capture
The user can create, edit and cancel a commitment manually. Manual records must be identified as manually entered and must not claim to have an external source.

### FR-03 Source capture
The Worker can inspect authorized Gmail messages using read-only access and read authorized Calendar events. Source content is untrusted data.

### FR-04 Extraction
The Worker can identify candidate commitments and extract title, description, owner, deadline, source, possible workspace misclassification flag (a transfer requires human approval; ADR-013), priority and uncertainty.

### FR-05 Review
The system can request clarification or human review when the extraction is ambiguous, conflicting, low confidence or consequential.

### FR-06 Persistence
The system stores commitments, source references, evidence, versions, approvals and audit events in the operational database (PostgreSQL proposed; ADR-005).

### FR-07 Monitoring
Background jobs identify upcoming, overdue and potentially neglected commitments. Repeated job execution must be safe and idempotent.

### FR-08 Follow-up preparation
The Worker can prepare follow-up text for review. MVP output remains inside LoopCloser; it does not send email or create Gmail drafts.

### FR-09 Reporting
The system can produce daily and weekly summaries with links to underlying records.

### FR-10 MCP connectivity
The Worker connects to the separately deployable LoopCloser MCP server, discovers capabilities and invokes authorized tools.

### FR-11 Approval
The system records action-specific approval requests and decisions. Approval must bind to the exact action payload or content hash and expire or become invalid when material content changes.

**Deferred from MVP (ADR-015):** external-action approval applies only if a later milestone introduces an external action. Human review for commitment review, completion confirmation (ADR-014) and workspace transfer (ADR-013) is unaffected and remains required in the MVP.

### FR-12 Audit
Significant operations are recorded with actor, workspace, operation, timestamp, outcome and relevant object identifiers.

## 8. Non-functional requirements

- Workspace isolation enforced server-side.
- Least-privilege OAuth scopes.
- Secure credential storage and rotation.
- UTC timestamps stored consistently; timezone retained for user-facing interpretation.
- Idempotent ingestion and scheduled jobs.
- Retry with bounded backoff and dead-letter or failed-job visibility.
- Database backup and tested restoration process.
- Structured logs and health checks.
- No secrets or unnecessary message bodies in logs.
- Accessible and responsive dashboard.
- Automated tests for authorization, state transitions and approval enforcement.
- Clear user-facing distinction between detected, suggested, approved, executed and verified.

## 9. MVP success measures

Initial targets to validate during testing, not claims of guaranteed performance:

- At least 95% of seeded, unambiguous test commitments are captured correctly.
- 100% of stored source-derived commitments retain a valid source reference or explicit source-unavailable state.
- 100% of cross-workspace access tests are denied.
- 100% of prohibited external actions are blocked in MVP.
- Reprocessing the same source does not create duplicate active records.
- Scheduled monitoring can recover after restart without duplicate side effects.
- Users can trace why a commitment exists and how its status changed.
- Every completion state has an explicit human confirmation, with supporting evidence recorded where available (ADR-014).

## 10. Assumptions and constraints

- Gmail is read-only for the MVP.
- Calendar is read-only for the MVP.
- The first deployment is cloud-hosted; local development is supported.
- The default display timezone is configurable and initially set to Asia/Karachi. Store timestamps in UTC.
- Groq is the proposed initial model provider (ADR-008, Proposed), behind an abstraction so provider changes do not require rewriting domain logic.
- PostgreSQL is the proposed authoritative operational store (ADR-005, Proposed).
- The MCP server is independently deployable and independently testable.
- A model's confidence score is a routing signal, not a calibrated probability or permission grant.

## 11. Definition of product success

A user can capture a real commitment from a permitted source, inspect its evidence, track its status and deadline, receive a proactive reminder, prepare a follow-up, and record completion without losing the source or historical record. The system does so while respecting workspace boundaries and never performing an unauthorized external action.

## 12. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-14 | FR-04 "workspace suggestion" replaced by a misclassification flag; transfers require human approval (ADR-013) |
| 1.2.0 | 2026-12-14 | §1 and §9 completion wording aligned: completion requires explicit human confirmation (ADR-014) |
| 1.3.0 | 2026-12-15 | §3 step 7 "follow-up text"; approval records moved from MVP to Future candidates; FR-11 marked deferred from MVP (ADR-015) |
| 1.4.0 | 2026-12-15 | §10 and FR-06 PostgreSQL wording marked as proposed (ADR-005 remains Proposed); §10 Groq wording marked as proposed (ADR-008 remains Proposed) |
