# Architecture Decision Log — LoopCloser AI

**Document ID:** LCA-DOC-009  
**Version:** 1.0.0  
**Status:** Proposed decisions for review

## ADR-001 — Personal and Professional scope

**Status:** Confirmed by project owner  
**Decision:** Support both Personal and Professional workspaces from the initial design.  
**Reason:** One Worker should serve real personal and professional workflows.  
**Consequences:** Workspace isolation is a foundational requirement, not a later enhancement.

## ADR-002 — Modular application architecture

**Status:** Confirmed by project owner  
**Decision:** Use a modular application with an independently deployable MCP server, not a full microservices estate.  
**Reason:** Preserve clear boundaries while limiting operational complexity.  
**Consequences:** Domain modules remain independently testable; MCP has its own process and deployment boundary.

## ADR-003 — Gmail read-only for MVP

**Status:** Confirmed by project owner  
**Decision:** Gmail access is read-only. Follow-up text is prepared inside LoopCloser.  
**Reason:** Minimize OAuth permissions and avoid external side effects in the first release.  
**Consequences:** No Gmail draft creation, sending, marking read, labels, archive or delete operations in MVP.

## ADR-004 — Cloud deployment with local development

**Status:** Confirmed by project owner  
**Decision:** Deploy services to the cloud while supporting local development.  
**Reason:** The Worker and MCP server should be usable independently and capable of proactive operation.  
**Consequences:** Separate environments, secret management, TLS and deployment runbooks are required.

## ADR-005 — PostgreSQL as operational source of truth

**Status:** Proposed  
**Decision:** Use PostgreSQL for commitments, sources, evidence, versions, approvals, jobs and audit records.  
**Reason:** Relational integrity, transactions and queryability are important for operational records.  
**Consequences:** Do not make vector memory the only store for commitments.

## ADR-006 — MCP server is independently deployable

**Status:** Proposed  
**Decision:** Build `loopcloser-mcp` as a separate MCP service with tools, resources and prompts.  
**Reason:** It should be reusable by the Worker and other authorized MCP clients.  
**Consequences:** Independent authentication, authorization, schemas, tests and documentation are required.

## ADR-007 — Human approval for external side effects

**Status:** Proposed  
**Decision:** External writes require explicit, action-specific approval and a fresh server-side policy check.  
**Reason:** Prevent model-generated intent from becoming unauthorized action.  
**Consequences:** MVP has no Gmail or Calendar writes.

## ADR-008 — Groq behind a provider abstraction

**Status:** Proposed  
**Decision:** Use Groq initially, with an abstraction around model calls.  
**Reason:** Keep provider choice replaceable and isolate provider-specific code.  
**Consequences:** Model output must be schema-validated and cannot enforce security policy.

## ADR-009 — APScheduler initially

**Status:** Proposed  
**Decision:** Use APScheduler for initial scheduled workflows, with durable job state and idempotency in PostgreSQL.  
**Reason:** Keep the first release understandable. Reassess if distributed scheduling or throughput requirements exceed this design.  
**Consequences:** Do not rely on in-memory schedules as the only source of truth.

## ADR-010 — No mandatory vector database in MVP

**Status:** Proposed  
**Decision:** Start with relational and text search; add vector retrieval only if evaluation demonstrates a need.  
**Reason:** Avoid unnecessary infrastructure and complexity.  
**Consequences:** Memory retrieval requirements must be evaluated against real queries.

## Open decisions before implementation

1. Exact authentication provider and account model.
2. Whether the first release is single-user only or includes invited workspace members.
3. Exact Gmail and Calendar OAuth scopes after reviewing current provider requirements.
4. Source excerpt retention and user deletion policy.
5. Hosting provider and region.
6. Notification channel for reminders.
7. Exact MCP SDK and protocol version to pin.
8. Model selection, cost limits and provider data-retention review.
9. Whether the scheduler is one dedicated process or a managed job service.
10. Whether follow-up drafts should be exportable as plain text in MVP.

## Change procedure

For every material decision change:
1. Create a proposed ADR update.
2. Explain alternatives and consequences.
3. Obtain owner approval.
4. Increment the document version.
5. Preserve the previous decision history.
6. Update dependent contracts and tests.
