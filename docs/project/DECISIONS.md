# Architecture Decision Log — LoopCloser AI

**Document ID:** LCA-DOC-009  
**Version:** 1.12.0  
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

## ADR-011 — Milestone order and single source of truth

**Status:** Confirmed by project owner (2026-12-14)  
**Decision:** `DEVELOPMENT_ROADMAP.md` is the single authoritative milestone order: M0 Project Foundation, M1 System Design, M2 Backend and Database Foundation, M3 Independent MCP Server, M4 AI Worker, M5 Frontend Dashboard, M6 Gmail and Calendar Read-only Integrations, M7 Monitoring and Automation, M8 Production and Cloud Deployment. `CLAUDE.md` summarizes this order and defers to the roadmap.  
**Reason:** Roadmap v1.0.0 and `CLAUDE.md` v1.0.0 gave conflicting orders; the old roadmap built the MCP server before the database it depends on; a design milestone is needed before coding.  
**Consequences:** Application coding starts only after M1 approval. Shared domain logic is built in M2 and reused by the MCP server rather than duplicated. Integrations follow the dashboard so review workflows exist before real source data arrives.  
**Superseded:** Roadmap v1.0.0 milestone order and `CLAUDE.md` v1.0.0 §15 phases (archived in `history/v1.0.0/`).

## ADR-012 — Documentation set approved as the working design baseline for M1

**Status:** Confirmed by project owner (2026-12-14)  
**Decision:** The documentation set — the ten project documents in `docs/project/` (`README.md`, `PROJECT_BRIEF.md`, `AUTHORITY_ENVELOPE.md`, `REVIEW_CONTRACT.md`, `MCP_SERVER_REQUIREMENTS.md`, `ARCHITECTURE.md`, `DATABASE_DESIGN.md`, `SECURITY.md`, `DEVELOPMENT_ROADMAP.md`, `DECISIONS.md`) and the root `CLAUDE.md` — is approved as the working design baseline and starting point for M1 — System Design.  
**Scope and limits:**
- The documents are the starting point for M1 design work; M1 designs must be consistent with them.
- This approval does not approve every proposed technology, architecture choice or implementation detail described in the documents.
- ADR-001, ADR-002, ADR-003, ADR-004 and ADR-011 retain their existing Confirmed status.
- ADR-005, ADR-006, ADR-007, ADR-008, ADR-009 and ADR-010 remain Proposed. Each requires individual owner approval before it is treated as confirmed.
- Any departure from the approved documentation baseline requires owner approval and a recorded decision in this log.

**Reason:** M1 needs an agreed starting point, while individual technology and architecture choices still require separate review.  
**Consequences:** M1 may use Proposed decisions as working assumptions only, and must identify every design element that depends on a Proposed decision. This ADR does not authorize starting M1; M1 begins only after explicit owner authorization (ADR-011).

## ADR-013 — Gmail connection workspace ownership and cross-workspace transfer

**Status:** Confirmed by project owner (2026-12-14)  
**Decision:**
1. Every Gmail connection belongs to exactly one workspace: Personal or Professional.
2. A connection cannot silently provide data to both workspaces.
3. Imported emails and extracted commitments remain within their assigned workspace.
4. The AI Worker may flag an email or commitment as potentially misclassified, based only on information available within its current workspace.
5. The Worker may propose a transfer to the other workspace, but must not perform it automatically.
6. A transfer requires explicit human review and approval.
7. The review shows the original email or source evidence, the proposed destination, and the relevant extracted commitment information.
8. Approved transfers preserve source provenance and create an auditable transfer record.
9. The Worker must not inspect the destination workspace to make classification or transfer decisions.
10. A rejected proposal leaves the original record and its workspace ownership unchanged.

**Reason:** Resolves Phase 0 conflict C3 between workspace suggestion (PROJECT_BRIEF FR-04, REVIEW_CONTRACT §4) and strict workspace isolation (AUTHORITY_ENVELOPE §5).  
**Consequences:** Transfer is a human-approved operation, not a Worker capability. Workspace isolation remains strict for the Worker. Transfer mechanics are designed in M1.  
**Open design points for M1** (not decided by this ADR):
- (a) Move versus copy-with-provenance, and what remains in the origin workspace.
- (b) How the source record is represented in the destination workspace.
- (c) Duplicate checking in the destination after approval, performed by trusted domain logic, never by the Worker.
- (d) Whether the same Google account may be connected separately to each workspace.
- (e) Whether these rules also apply to Calendar connections.
- (f) Where transfer proposals are stored, without adding a new lifecycle status.

## ADR-014 — Commitment completion authority

**Status:** Confirmed by project owner (2026-12-14)  
**Decision:**
1. Only an authorized human user may explicitly mark a commitment as `completed` in the MVP.
2. The AI Worker must never independently set a commitment to `completed`.
3. The Worker may identify possible completion evidence from connected sources and associate it with a commitment.
4. The Worker may recommend completion and explain the supporting evidence, but the recommendation does not change the commitment's status.
5. A human must review and explicitly confirm completion before the status changes.
6. Rejected or insufficient evidence leaves the commitment's existing status unchanged.
7. Evidence discovery, evidence assessment and the human completion decision are separately auditable.
8. A message saying work is complete is not automatically proof that the commitment has been fulfilled.
9. Deterministic verification may be considered in a later milestone, but it must not silently grant the Worker authority to mark commitments completed.

**Reason:** Resolves Phase 0 conflict C5. AUTHORITY_ENVELOPE §4 allowed internal status updates at A1 without excluding `completed`, and several documents allowed completion on "user confirmation or evidence".  
**Consequences:**
- `completed` is a human-only transition in the MVP.
- It is enforced server-side in the shared domain logic used by both the API and the MCP server, not by prompts.
- Completion recommendations never act as a status.

**Open design points for M1** (not decided by this ADR):
- (a) Where completion recommendations are stored, without adding a new lifecycle status.
- (b) How the MCP `change_commitment_status` tool rejects `completed` when the caller is the Worker or a service identity.
- (c) The audit event types for evidence discovery, evidence assessment and the human decision.

## ADR-015 — Defer external-action approval tools from the MVP

**Status:** Confirmed by project owner (2026-12-15)  
**Decision:**
1. `request_action_approval` and `get_approval_status` are deferred from the MVP and must not be exposed by the MCP server.
2. The MVP has no external-action approval workflow.
3. This does not remove or weaken human review requirements for:
   - commitment capture and review;
   - completion evidence and human completion confirmation (ADR-014);
   - cross-workspace transfer proposals (ADR-013);
   - any other human checkpoint in the approved contracts.
4. These tools are reconsidered only when a later milestone introduces an external action that genuinely requires them.

**Reason:** The MVP has no external actions requiring approval (ADR-003; AUTHORITY_ENVELOPE §4). Keeping these tools would add unused approval infrastructure. Resolves the first part of Phase 0 conflict C6.  
**Consequences:**
- `execute_approved_action` remains future and disabled.
- ADR-007 remains Proposed and governs future external actions.
- Approval-specific tests and security gates apply only when external-action approvals exist.

**Open design points for M1** (not decided by this ADR):
- (a) Whether the `approvals` entity in DATABASE_DESIGN, ARCHITECTURE and PROJECT_BRIEF should be deferred or retained in the M1 schema.
  - *Resolution note (2026-12-15):* resolved for the MVP by ADR-021 #4. The `approvals` entity and the external-action approval workflow are excluded from the MVP domain model. The ordinary human review checkpoints remain (Decision 3 above). The remaining work is to align the affected governing documents (PROJECT_BRIEF, DATABASE_DESIGN, ARCHITECTURE, REVIEW_CONTRACT) when the approved M1 design is folded into them, with owner approval. This ADR's decision and status are unchanged.
- (b) Confirm that MVP tools use appropriate human-review restrictions and do not misuse external-action approval error codes.

## ADR-016 — Rename follow-up preparation tool to `prepare_followup_text`

**Status:** Confirmed by project owner (2026-12-15)  
**Decision:**
1. `create_followup_draft` is renamed `prepare_followup_text`.
2. The MVP tool may:
   - prepare suggested follow-up text;
   - include relevant commitment context and source references;
   - return the prepared text to the caller for human review;
   - store a preparation record internally if the approved data design supports it.
3. The MVP tool must not:
   - create an actual Gmail draft;
   - send an email;
   - modify Gmail or Calendar;
   - claim that a message has been drafted or sent externally.
4. A human may review and copy the prepared text manually.
5. Authority level: A2.

**Reason:** "Draft" could be confused with a real Gmail draft, which ADR-003 excludes. Resolves the second part of Phase 0 conflict C6.  
**Consequences:**
- Prepared text inside LoopCloser remains distinct from a Gmail draft.
- The tool matches the existing AUTHORITY_ENVELOPE §4 row "Prepare follow-up text inside LoopCloser" (A2).
- Open decision #10 is narrowed: manual copying is permitted; whether an export feature is offered remains open.

**Open design point for M1** (not decided by this ADR):
- (a) Whether and how preparation records are stored.

## ADR-017 — One AI Worker Orchestrator with Four Modular Capabilities

**Status:** Confirmed by project owner (2026-12-15)  
**Decision:**
1. The MVP uses one logical AI Worker identity and one orchestrator, not independently deployed Workers.
2. The orchestrator coordinates four modular capabilities:
   - **Commitment Capture** — identifies and extracts commitments from connected sources.
   - **Commitment Monitoring** — monitors deadlines, changes and outstanding commitments.
   - **Follow-up Preparation** — prepares suggested follow-up text for human review.
   - **Completion Verification** — discovers possible completion evidence and recommends a decision for human confirmation.
3. The capabilities:
   - are independently testable;
   - are not separate AI Workers;
   - do not have separate Worker identities;
   - do not have independent schedulers;
   - do not have separate deployment lifecycles in the MVP;
   - operate through shared domain services and approved contracts;
   - are coordinated by the single orchestrator.
4. Future separation into independently deployed Workers requires a documented ADR supported by actual workload, scaling or architectural needs.

**Reason:** A single orchestrator keeps the first release understandable and limits operational complexity, consistent with ADR-002, ARCHITECTURE §10 and PROJECT_BRIEF §6. Resolves Phase 0 conflict C7: ARCHITECTURE §7 showed four separate Worker packages while other documents require a single orchestrator.  
**Consequences:**
- Modular capabilities are code modules inside one Worker; they are not separately deployed Workers.
- Existing rules apply unchanged to every capability: workspace isolation; completion requires human confirmation and Completion Verification only recommends (ADR-014); workspace transfers require human review (ADR-013); Follow-up Preparation produces internal text only (ADR-016); approval tools remain deferred (ADR-015).
- The Worker reaches the MCP server through a real MCP client connection, and the MCP server remains usable by other compatible MCP clients.
- This ADR does not authorize implementation or start M1; milestone order remains governed by ADR-011.

**Open design points for M1** (not decided by this ADR):
- (a) Reporting responsibility, and whether reporting is a capability or a shared service.
- (b) Ownership of source normalization.
- (c) Ownership of duplicate-candidate analysis.
- (d) Ownership of context retrieval.
- (e) Ownership of workspace-misclassification detection.
- (f) Orchestrator deployment location.
- (g) Scheduler triggering and authentication of the Worker.
- (h) Whether `worker_runs` is recorded per capability or at orchestrator level.

## ADR-018 — Deferred decisions are resolved before their dependent milestone

**Status:** Principle confirmed by project owner (2026-12-15). The milestone mappings in Decision 3 marked "Proposed" are not yet approved.  
**Decision:**
1. **Approved principle:** every deferred decision must be resolved before the milestone that depends on it. Decisions should not be made prematurely; resolve them when the relevant milestone provides sufficient technical context.
2. **Recording:** each resolved decision is recorded in `DECISIONS.md`. Where a decision materially affects architecture, security or authority, a separate ADR is proposed for owner approval before the dependent milestone starts.
3. **Milestone mapping.** "Documented" means existing project documentation already supports the dependency. "Proposed" means it is a proposal that becomes binding only after owner approval.

| Deferred decision | Resolve | Basis | Status |
|---|---|---|---|
| Authentication provider (#1) | Before M2 | Roadmap M1 requires authentication design; M2 implements authentication | Documented |
| | During M1 | Fits the M1 authentication and service-identity design | Proposed |
| OAuth scopes (#3) | Before M6 | CLAUDE.md §11 ("Before implementation… Confirm the minimum required OAuth scopes"); Roadmap M6 | Documented |
| Data retention policy (#4) | Before production (M8) | DATABASE_DESIGN §7; SECURITY §7 | Documented |
| | Before M6 | M6 is the first milestone that stores real personal source content | Proposed |
| Hosting provider and deployment region (#5) | Before M8 | Roadmap M8 "Cloud deployment"; CLAUDE.md §19 | Documented |
| | Local or container deployment may be used before M8, including for the M3 independent deployment setup | Avoids choosing a host prematurely | Proposed |
| Notification channel (#6) | Before M7 | Roadmap M7 (reminder records; the exit gate covers notifications) | Proposed |
| MCP SDK and protocol version (#7) | Before M3 | MCP_SERVER_REQUIREMENTS §2 (versions "must be pinned and recorded"); CLAUDE.md §10.1 | Documented |
| Model selection and cost limits (#8) | Before M4 | Roadmap M4 (LLM provider abstraction, extraction pipeline); CLAUDE.md §19 | Proposed |

**Reason:** Records the approved approach for Phase 0 Question 9. Early decisions would rest on too little information; late decisions would block milestones.  
**Consequences:**
- Before requesting approval to start a milestone, Claude Code lists the deferred decisions that milestone depends on and proposes a resolution for each unresolved one.
- No answer to a deferred decision is assumed or invented (CLAUDE.md §21).
- This ADR selects no technology. Groq (ADR-008), APScheduler (ADR-009) and every other proposed technology keep their current status.
- This ADR does not start M1 or authorize implementation.

**Not covered by this ADR:**
- Open decisions #2 (single-user or invited members), #9 (scheduler process) and #10 (exporting follow-up text).
- Phase 0 data-model additions and runtime choices, which remain open.

**Update (2026-12-15):** The Phase 0 runtime choices and data-model additions listed above were later resolved by ADR-019 (approved runtime baseline) and ADR-020 (data-model additions approved as M1 design requirements). The decision recorded above is unchanged.

## ADR-019 — Approved runtime baseline

**Status:** Confirmed by project owner (2026-12-15)  
**Decision:**
1. The approved runtime baseline is:

| Area | Approved choice |
|---|---|
| Python | Python 3.12 |
| Node.js | Node.js 24 LTS |
| Python package manager | uv |
| Node.js package manager | npm |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Local PostgreSQL | Docker Compose |

2. Docker Compose is approved for running PostgreSQL in local development only. It is not a production hosting or deployment decision, which remains open decision #5 (ADR-018).
3. This ADR approves only the seven items in the table above. It does not confirm PostgreSQL (ADR-005), Groq (ADR-008), APScheduler (ADR-009), FastAPI or Next.js, and their status is unchanged. The runtime choices apply to those technologies if and when they are confirmed.
4. Exact versions, support windows and compatibility are verified during M1 — System Design, as an M1 deliverable, and recorded before any implementation. Exact versions are then pinned during implementation (ARCHITECTURE §9).

**Reason:** Records the approved answer to Phase 0 Question 10. Replaces "a maintainable ORM or approved database layer" (CLAUDE.md §6) and gives "documented runtime versions" a reference.  
**Consequences:**
- No tool installation, configuration, Docker, migration or deployment files are authorized, and M1 does not start.
- Installing uv, Node.js or Docker on a development machine requires an explanation and owner approval (CLAUDE.md §6 and §16.3).
- Any change to a baseline choice that the M1 review shows is needed requires owner approval and a new ADR.

**Open design points for M1:**
- (a) Exact Python 3.12, Node.js 24, uv, SQLAlchemy and Alembic versions.
- (b) Compatibility with FastAPI, the official MCP Python SDK, APScheduler, Pydantic and Next.js.
- (c) SQLAlchemy usage style (synchronous or asynchronous) and the PostgreSQL driver.
- (d) PostgreSQL major version for the local container and how it matches the hosted database.
- (e) Lockfile and version-pinning policy (uv and npm).
- (f) Support windows: Python 3.12 receives security fixes only until about October 2028; Node.js 24 is in maintenance LTS until 30 April 2028. Includes a supported way to install Python 3.12 on Windows.

## ADR-020 — Data-model additions approved as M1 design requirements

**Status:** Confirmed by project owner (2026-12-15)  
**Decision:**
1. The M1 design must include:
   1. people and contacts, including responsibility direction: who owes something, and who is waiting for someone else;
   2. commitment candidates;
   3. human review decisions;
   4. follow-up proposals;
   5. daily and weekly reports;
   6. notifications and preferences;
   7. ingestion/synchronization history;
   8. date-only deadlines.
2. These are design requirements only. They do not approve a finalized database schema, entity names, fields or migrations, and do not authorize implementation. The finalized schema is an M1 deliverable that requires owner approval (Roadmap M1 exit gate).

**Reason:** Records the approved answer to Phase 0 Question 8. DATABASE_DESIGN §2 does not yet model these needs.  
**Consequences:**
- DATABASE_DESIGN.md stays unchanged until the M1 schema design.
- Existing rules apply to every addition: workspace isolation; follow-up proposals are internal text only (ADR-016); review decisions never let the Worker complete a commitment (ADR-014); transfers require human review (ADR-013); date-only deadlines are not turned into invented times (CLAUDE.md §7.3; REVIEW_CONTRACT).
- The notification channel remains open decision #6 (ADR-018).

**Open design points for M1:**
- (a) How each addition relates to existing entities: `reminders` and notifications; `memory_records` and preferences; `approvals` (ADR-015 (a)); follow-up storage (ADR-016 (a)); `worker_runs` (ADR-017 (h)).
- (b) The exact field or representation of responsibility direction for people and contacts.
- (c) How date-only deadlines sit alongside UTC timestamps.
- (d) Retention of candidates and synchronization history (open decision #4).

## ADR-021 — Stage 1 Domain-Model Decisions

**Status:** Confirmed by project owner (2026-12-15)  
**Context:** During M1 Stage 1 (domain model), the owner directed several design choices while reviewing the draft `docs/design/DOMAIN_MODEL.md`. Most are modelling details that remain in that draft. The five decisions below are recorded together, in one ADR, because they materially affect authority, workspace isolation or integration scope (ADR-018 #2). Minor modelling details are not promoted into separate ADRs.  
**Decision:**
1. **Calendar's limited role.** Calendar events must never create commitment candidates. They may provide context for existing commitments, and a Calendar event may be attached to an existing commitment as potential completion evidence. The existence, occurrence or completion of a Calendar event does not prove that a commitment was completed; only an authorized human may confirm completion (ADR-014).
2. **Candidate and commitment separation.** Commitment Candidates are distinct from confirmed Commitments. A candidate is not a commitment and has no lifecycle status.
3. **Review model.** A shared review queue is used for human checkpoints, and each review type keeps its own permitted outcomes. Completion Decision is a type of Review Decision, not a separate decision record. Only an authorized human's confirmation produces `completed` (ADR-014).
4. **No approvals entity in the MVP.** The external-action approvals entity and approval workflow are excluded from the MVP domain model and remain deferred under ADR-015. Ordinary human review checkpoints remain: commitment review, completion confirmation (ADR-014) and workspace transfer review (ADR-013).
5. **Workspace-specific Person records.** Personal and Professional workspaces maintain separate Person records, including separate self-Person records for the same User. Person records must not be linked across workspaces.

**Reason:** Records the owner-directed Stage 1 decisions that affect authority, isolation or integration scope in one place (domain-model question U13), consistent with ADR-018 #2, without creating an ADR for every modelling detail.  
**Not decided by this ADR:**
- The domain model as a whole. `docs/design/DOMAIN_MODEL.md` remains a draft until the owner approves it (Roadmap M1 exit gate).
- Minor modelling details, which remain documented in the domain-model draft: the priority scale, follow-up proposal states, report snapshots, self-Person mechanics and decision supersession mechanics.
- Database schema, entity names, fields and migrations (ADR-020 #2).
- Calendar connection ownership, isolation and transfer rules (ADR-013 (d), (e)), and transfer mechanics (ADR-013 (a)–(c), (f)).
- Lifecycle transition rules, which are designed in M1 Stage 2.

**Consequences:**
- Answers ADR-015 open point (a) for the MVP: the `approvals` entity is not part of the MVP domain model. PROJECT_BRIEF, DATABASE_DESIGN, ARCHITECTURE and REVIEW_CONTRACT still mention approvals; they are updated only when the approved M1 design is folded into the governing documents, with owner approval.
- Calendar remains read-only (CLAUDE.md §9.1; AUTHORITY_ENVELOPE §4; PROJECT_BRIEF §10). ADR-003 covers Gmail only. Decision 1 adds no Calendar capability.
- ADR-017 is unchanged: Completion Verification only recommends, and the single Worker identity cannot make a Review Decision.
- ADR-020 requirements for candidates (#2) and human review decisions (#3) are met by design; ADR-020 #2 still applies, so no schema is finalized.
- This ADR selects no technology. ADR-005 to ADR-010 remain Proposed, and ADR-019 is unchanged.
- This ADR does not approve the domain model, start Stage 2 or M2, or authorize implementation; milestone order remains governed by ADR-011.

**Update (2026-12-15):** The project owner approved `docs/design/DOMAIN_MODEL.md` version 1.0.0 as the M1 Stage 1 domain model. Owner-directed choices are approved; Claude Code's recommendations are approved as the Stage 1 baseline, revisable by later stages with owner approval, except those tied to an open question; unresolved questions remain open. The model is not yet folded into the governing documents. This approval does not pass the M1 exit gate, start Stage 2 or M2, or authorize implementation. The decision and status recorded above are unchanged.

## Open decisions before implementation

1. Exact authentication provider and account model.
2. Whether the first release is single-user only or includes invited workspace members.
3. Exact Gmail and Calendar OAuth scopes after reviewing current provider requirements.
4. Data retention and deletion policy: source metadata, source excerpts, audit records, legal and contractual exceptions, backups, deletion propagation, and relevant model-provider data handling (DATABASE_DESIGN §7; SECURITY §7).
5. Hosting provider and region.
6. Notification channel for reminders.
7. Exact MCP SDK and protocol version to pin.
8. Model selection, cost limits and provider data-retention review.
9. Whether the scheduler is one dedicated process or a managed job service.
10. Whether prepared follow-up text should be exportable as plain text in MVP (ADR-016; formerly "follow-up drafts").

## Change procedure

For every material decision change:
1. Create a proposed ADR update.
2. Explain alternatives and consequences.
3. Obtain owner approval.
4. Increment the document version.
5. Preserve the previous decision history.
6. Update dependent contracts and tests.

## Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-14 | Added ADR-011 (milestone order) |
| 1.2.0 | 2026-12-14 | Added ADR-012 (working design baseline for M1) |
| 1.3.0 | 2026-12-14 | Added ADR-013 (Gmail connection workspace ownership and cross-workspace transfer) |
| 1.4.0 | 2026-12-14 | Added ADR-014 (commitment completion authority) |
| 1.5.0 | 2026-12-15 | Added ADR-015 (approval tools deferred from MVP) and ADR-016 (`prepare_followup_text`) |
| 1.6.0 | 2026-12-15 | Added ADR-017 (one AI Worker orchestrator with four modular capabilities) |
| 1.7.0 | 2026-12-15 | Added ADR-018 (deferred decisions resolved before their dependent milestone); open decision #4 scope expanded to match DATABASE_DESIGN §7 and SECURITY §7; #10 wording aligned with ADR-016 |
| 1.8.0 | 2026-12-15 | Added ADR-019 (approved runtime baseline; exact versions verified in M1) and ADR-020 (data-model additions approved as M1 design requirements) |
| 1.9.0 | 2026-12-15 | ADR-018: added an update note referencing ADR-019 and ADR-020 (no change to its decision or status) |
| 1.10.0 | 2026-12-15 | Added ADR-021 (Stage 1 domain-model decisions) |
| 1.11.0 | 2026-12-15 | ADR-015: resolution note added to open point (a), resolved for the MVP by ADR-021 #4 (no change to its decision or status); ADR-021: Calendar read-only citation corrected from ADR-003 to CLAUDE.md §9.1, AUTHORITY_ENVELOPE §4 and PROJECT_BRIEF §10 |
| 1.12.0 | 2026-12-15 | ADR-021: added an update note recording the owner's approval of the Stage 1 domain model (no change to its decision or status) |
