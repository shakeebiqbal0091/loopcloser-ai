# System Architecture — LoopCloser AI

**Document ID:** LCA-DOC-005  
**Version:** 1.4.0  
**Status:** Proposed for owner review

## 1. Confirmed architecture choice

A modular application architecture with an independently deployable MCP server.

This is not a full microservices system. The API and domain modules may initially deploy as one application. The MCP server is a separate service with a defined contract. Background scheduling is logically separated and may initially run as a dedicated process/container.

## 2. Logical architecture

```mermaid
flowchart TB
    U[User]
    UI[Next.js Dashboard]
    API[FastAPI Application]
    W[AI Worker / Orchestrator]
    S[Background Scheduler]
    MCP[LoopCloser MCP Server]
    DB[(PostgreSQL)]
    G[Gmail Read-only Adapter]
    C[Google Calendar Read-only Adapter]
    L[LLM Provider Adapter]

    U --> UI
    UI --> API
    API --> W
    S --> W
    W <--> MCP
    API --> DB
    MCP --> DB
    W --> G
    W --> C
    G --> DB
    C --> DB
    W --> L
```

The MCP server is the reusable tool boundary. The Worker is an MCP client. The server must not trust the Worker to enforce permissions on its behalf.

## 3. Component responsibilities

### 3.1 Next.js dashboard
- Workspace selector.
- Commitment inbox and list.
- Commitment detail and evidence.
- Review queue.
- Approval inbox for future supported actions (deferred from MVP; ADR-015).
- Daily/weekly reports.
- Integration connection status.
- Policy and preference views.
- No direct database access.

### 3.2 FastAPI application
- Authentication/session handling.
- User and workspace APIs.
- Domain orchestration endpoints.
- Request validation.
- Policy context resolution.
- Dashboard-facing APIs.
- Integration connection lifecycle.
- API-level authorization.

### 3.3 AI Worker
One AI Worker orchestrator, with one logical Worker identity, coordinates four modular capabilities: Commitment Capture, Commitment Monitoring, Follow-up Preparation and Completion Verification (ADR-017). The capabilities operate through shared domain services and approved contracts. They are independently testable modules, not separate AI Workers, and have no separate Worker identities, independent schedulers or deployment lifecycles in the MVP.

The responsibilities below belong to the Worker as a whole; which capability owns each one is an open M1 design point (ADR-017).

- Source normalization.
- Commitment extraction.
- Classification and confidence routing.
- Duplicate candidate analysis.
- Context retrieval.
- Follow-up preparation.
- Report generation.
- Verification support.
- MCP client and tool discovery.
- No direct ability to bypass permission enforcement.

### 3.4 MCP server
- Commitment domain tools.
- Resources and prompts.
- Independent authentication and workspace checks.
- Data access and domain validation.
- Audit event creation.
- Stable schemas and error contracts.

### 3.5 Scheduler
- Periodic source synchronization.
- Deadline monitoring.
- Reminder generation.
- Daily/weekly report triggers.
- Retry and failure tracking.
- No broad, unscoped service credentials.

### 3.6 Integration adapters
Gmail and Calendar adapters use read-only scopes in MVP. They normalize provider data and preserve provider IDs. They do not modify provider content.

### 3.7 PostgreSQL
Authoritative store for users, workspaces, commitments, versions, source references, evidence, approvals, policies, job state, memory records and audit logs.

## 4. Important architectural boundary

The Worker may use the MCP server for commitment operations. Provider ingestion can initially be implemented through narrowly scoped Gmail and Calendar adapters in the application. If later exposed through MCP, those tools must preserve the same provider scopes and policy checks.

Do not make the MCP server a generic proxy to every connected account.

## 5. Main data flows

### Flow A — Gmail commitment capture
1. Scheduler or user-triggered sync requests authorized message metadata/content through read-only Gmail scope.
2. Adapter normalizes message data and provider identifier.
3. Worker receives only the required source content.
4. Source is treated as untrusted data.
5. Extraction produces a candidate with evidence and uncertainty.
6. Domain validation checks workspace, source idempotency and duplicate candidates.
7. MCP tool or trusted domain service creates a candidate/commitment.
8. Database stores source reference, commitment version and audit event.
9. Dashboard displays confirmed or review-required state.

### Flow B — Calendar context
1. Read authorized calendar events.
2. Normalize event time and timezone.
3. Compare against commitment deadlines.
4. Produce conflict suggestions.
5. Do not create or modify calendar events in MVP.

### Flow C — Proactive monitoring
1. Scheduler obtains due jobs.
2. Job includes explicit workspace context and idempotency key.
3. Worker queries upcoming and overdue commitments.
4. Rules calculate reminder eligibility.
5. Internal notification/report is created.
6. Job result is persisted.
7. Failed jobs retry safely with bounded backoff.

### Flow D — Follow-up preparation
1. Worker identifies a commitment awaiting follow-up.
2. Retrieves source and history.
3. Generates proposed text.
4. Stores the proposal inside LoopCloser.
5. User reviews and edits.
6. No Gmail draft or message is created/sent in MVP.

### Flow E — Completion
1. User marks a commitment completed, attaching evidence where available; attaching evidence alone does not complete it.
2. Domain validation checks allowed transition.
3. Evidence and version are recorded.
4. Audit event is appended.
5. Reports and monitoring exclude it from active overdue calculations.

## 6. Workspace isolation

Every domain query must be scoped to an authorized workspace. Use database constraints and, where appropriate, PostgreSQL row-level security as defense in depth. Do not rely solely on UI filtering.

Personal and Professional workspaces share code and infrastructure, not unrestricted data visibility.

## 7. Suggested repository layout

```text
loopcloser-ai/
├── apps/
│   ├── api/
│   └── dashboard/
├── worker/                 # single AI Worker orchestrator with four modular capabilities (ADR-017)
├── mcp-server/
│   ├── src/
│   │   ├── tools/
│   │   ├── resources/
│   │   ├── prompts/
│   │   ├── security/
│   │   ├── data_access/
│   │   └── server.py
│   └── tests/
├── packages/
│   ├── contracts/
│   ├── database/
│   ├── integrations/
│   └── shared/
├── policies/
├── docs/
├── tests/
├── .env.example
├── docker-compose.yml
└── README.md
```

This is a proposed layout, not a requirement to create every package immediately. Keep boundaries proportional to actual implementation.

## 8. Deployment topology

Cloud deployment with local development:
- Dashboard deployed as a web application.
- FastAPI deployed as an API service.
- MCP server deployed independently with its own HTTPS endpoint.
- PostgreSQL managed or securely hosted.
- Scheduler deployed as a separate process/container.
- Secrets stored in the hosting provider's secret manager.
- TLS for all remote service traffic.
- Separate development, staging and production environments.

Local development should use environment-based configuration and local containers where practical. No production secrets should be copied into local files or committed.

## 9. Technology baseline

| Layer | Proposed technology |
|---|---|
| Backend | Python / FastAPI |
| Worker | Python |
| MCP | Official MCP Python SDK |
| Transport | Streamable HTTP remotely; STDIO for local tests if useful |
| Database | PostgreSQL |
| Validation | Pydantic |
| Dashboard | Next.js / TypeScript |
| Python runtime | Python 3.12 (approved baseline; ADR-019) |
| Node.js runtime | Node.js 24 LTS (approved baseline; ADR-019) |
| Package managers | uv (Python), npm (Node.js) (approved baseline; ADR-019) |
| Database access | SQLAlchemy ORM with Alembic migrations (approved baseline; ADR-019) |
| Local PostgreSQL | Docker Compose, local development only (approved baseline; ADR-019) |
| LLM | Groq initially behind provider interface |
| Scheduler | APScheduler initially |
| Testing | pytest, API tests, MCP protocol tests, browser tests |
| Deployment | Cloud-hosted independent services |

Exact versions, support windows and compatibility of the approved runtime baseline (ADR-019) are verified during M1. Pin exact versions during implementation after that review. Avoid relying on unpinned latest dependencies.

## 10. Design constraints

- Avoid microservices until scaling or ownership boundaries justify them.
- Avoid a vector database until keyword/relational retrieval demonstrably falls short.
- Avoid multi-agent complexity until a single orchestrator cannot meet requirements.
- Keep business rules outside prompts.
- Keep external side effects outside model-controlled code paths.
- Use transactions and idempotency for state changes.
- Preserve source provenance and historical versions.

## 11. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-14 | Flow E step 1 clarified: attaching evidence alone does not complete a commitment (ADR-014) |
| 1.2.0 | 2026-12-15 | §3.1 approval inbox marked deferred from MVP (ADR-015) |
| 1.3.0 | 2026-12-15 | §3.3 single AI Worker orchestrator with four modular capabilities; §7 four separate Worker packages replaced by one `worker/` entry; §8 scheduler wording no longer says "worker process" (ADR-017) |
| 1.4.0 | 2026-12-15 | §9 approved runtime baseline recorded; version and compatibility verification deferred to M1 (ADR-019) |
