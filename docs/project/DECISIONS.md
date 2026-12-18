# Architecture Decision Log — LoopCloser AI

**Document ID:** LCA-DOC-009  
**Version:** 1.24.0\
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

**Status:** Confirmed by project owner (2026-12-16; ADR-024)\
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
| Authentication provider (#1) | Before M2 | Roadmap M1 requires authentication design; M2 implements authentication | Resolved by project owner (2026-12-18): Auth0, ADR-026 |
| | During M1 | Fits the M1 authentication and service-identity design | Proposed; superseded by the resolution in ADR-026 |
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

## ADR-022 — Commitment Status-Transition Authority

**Status:** Confirmed by project owner (2026-12-16), together with the approval of the Stage 2 specification `docs/design/STATE_TRANSITIONS.md` (version 1.0.0). Proposed 2026-12-15. Decisions 1–4 record the owner-directed Stage 2 Question A rule. The following were approved by the owner on 2026-12-15 as Stage 2 design direction: the direct-T2 rule (Decision 2 sub-point), the non-human actor scope (Decisions 5–6), the X1 and X4 decisions (Decisions 7–8), the Question B direction (open question (b)) and the recurrence direction (open question (d)). Open questions not answered by an owner direction remain open (see the update note below).  
**Context:** M1 Stage 2 specifies which actor may initiate each commitment status transition. REVIEW_CONTRACT §7 lists the permitted transitions but, apart from completion, reopening and archiving, does not say who may perform them. AUTHORITY_ENVELOPE §4 allows the Worker to "Update internal status" at A1 ("Allowed with history; excludes setting `completed`"). ADR-014 restricts only completion. The owner directed a narrower rule for the Worker (Stage 2, Question A). Because it materially affects authority, it is proposed as a separate ADR (ADR-018 #2).  
**Proposed decision:**
1. The AI Worker may:
   1. create a Commitment at `detected`, only under the REVIEW_CONTRACT §4 conditions for automatic internal capture;
   2. move a Commitment from `detected` to `needs_review`.
2. Every other commitment status transition requires a decision by an authorized human user in the commitment's workspace. In particular, the Worker cannot move a Commitment from `detected` to `confirmed`, and cannot independently confirm, cancel, move between working statuses, reopen, complete or archive a Commitment.
   - *Direct `detected` → `confirmed` (T2)* (owner-approved design direction, 2026-12-15): a direct T2 transition is invalid and unavailable in the MVP for every actor, human or non-human, and a direct T2 request is rejected as not permitted. The supported path is T1 (`detected` → `needs_review`) followed by T3 (`needs_review` → `confirmed`), initiated as one human action and supported by a commitment-review *confirm* Review Decision; each transition receives its own Commitment Version and Audit Event. This grants no additional authority to the Worker, the scheduler or any system identity. It concerns an existing `detected` Commitment only and does not prohibit manual human creation directly at `confirmed` (N3) or a human candidate-review *Confirm (promote)* decision creating a Commitment at `confirmed` (N4). See STATE_TRANSITIONS §4, §7, §13.
3. The Worker may discover and assess completion evidence and recommend completion, but cannot make the completion decision (ADR-014).
4. This rule narrows the AUTHORITY_ENVELOPE §4 "Update internal status" permission for the Worker. It adds no authority to any actor and changes no authority level.
5. **Non-human actor scope** (owner-approved design direction, 2026-12-15). No non-human actor — the AI Worker, the scheduler, or any system or background service identity — may decide a commitment status. The two operations in Decision 1 belong to the Worker only. The scheduler and system identities have no status operations of their own. Every other status transition requires a decision by an authorized human user in the commitment's workspace.
6. **Executing a human decision** (owner-approved design direction, 2026-12-15). Trusted domain logic may carry out a status transition only as the recorded execution of a specific human decision. Carrying out a human decision does not make the executing actor the decision-maker, and gives it no authority to choose, alter, repeat or extend the transition. In particular, a scheduler or system process must not create a recurrence occurrence at `confirmed` on its own. Such execution is limited to the same human-initiated action in which the decision is made (Decision 7).
7. **No delayed execution of human decisions in the MVP (X1)** (owner-approved design direction, 2026-12-15). An authorized human decision must be applied as part of the same human-initiated action in which it is made. It cannot be stored, queued or scheduled for execution after that action has ended. Earlier authorization does not authorize later execution. An action requiring human authority needs an authorized human decision at the time the action is performed.
   - *Same human-initiated action:* not defined as a single HTTP request, database transaction, API call or process execution; how it is represented and processed is decided in the relevant later M1 design stages.
   - *Scope:* human-authorized operations in the MVP, including commitment status transitions requiring human authority, manual Commitment creation requiring human authority, Candidate promotion, Review Decisions, workspace-transfer approvals and execution, and other human-authorized operations covered by the existing authority model; every non-human actor that might otherwise execute a human decision later (the Worker, the scheduler, background services and system identities).
   - *Permitted:* trusted domain logic carrying out a specific recorded human decision within the same human-initiated action; multi-step operations such as T1 followed by T3, and C1, when they form one human-initiated action; reminders, notifications, reports and derived overdue status; monitoring, follow-up preparation, completion recommendations and pre-filled occurrence forms. These do not independently decide or authorize a human-controlled action.
   - *Prohibited:* storing, queueing or scheduling a human decision for execution after the human-initiated action has ended; a Worker, scheduler, background service or system identity executing a human decision later; treating an earlier human authorization as continuing authority.
   - *Failure:* if a decision cannot be completed as part of the human-initiated action, no later background execution is authorized. Any partial effects and recovery requirements must follow the separately defined transaction and recovery rules. No atomicity guarantee is introduced by this decision; transaction atomicity, failure handling and recovery mechanics remain deferred to Stage 8.
   - *Consequences:* approved workspace transfers are executed as part of the approving human-initiated action, subject to the Stage 3 design; X2 and X3 may become unnecessary for the MVP but are not resolved; X5 remains deferred to Stage 8, and a retry of the same request is considered under the separately approved idempotency and recovery design; future delayed execution requires a separate ADR and AUTHORITY_ENVELOPE §11 change control.
8. **No standing instructions in the MVP (X4)** (owner-approved design direction, 2026-12-15). No instruction, setting, preference, memory or Recurrence Series may independently authorize future actions that require human authority, whether repeated or triggered by a condition. Each action requiring human authority needs its own authorized human decision.
   - *Scope:* human-authorized MVP actions and all non-human actors.
   - *Permitted:* a Recurrence Series providing templates and pre-fill information; reminding users that occurrences are due; Notification Preference and Preference Memory influencing reminders, notifications and preparation; read-only source synchronization under its existing authorization; registered scheduler jobs performing monitoring, reminders and reports; the Worker's independently permitted operations in Decision 1 (N1 and T1), which remain governed by Question A and are not delegated human authority.
   - *Prohibited:* automatic creation of Recurrence Series occurrences; automatic or scheduled archiving, cancelling, confirming, reopening, completing or transferring; rules such as "always confirm items from sender X"; using a preference or memory as permission; deriving Worker, scheduler or system authority from a Recurrence Series or setting; treating a continuing instruction as authorization for future human-controlled actions.
   - *Consequences:* the Stage 2 Question F human-only occurrence creation rule is unchanged; standing authorization from a series (F-2) remains unadopted; the Stage 2 no-automatic-archiving rule is unchanged; future exceptions require a separate ADR, threat review and AUTHORITY_ENVELOPE §11 change control; no new authority type is created.
   - *Relationship to Decision 7:* two separate decisions implementing the same principle for different cases. Decision 7 prohibits carrying one human decision forward for later execution; Decision 8 prohibits continuing authority that could trigger repeated or condition-based actions, including actions that might otherwise occur immediately after a condition is detected.

**Relationship to ADR-014:** ADR-014 already makes `completed` human-only, and REVIEW_CONTRACT §7 already makes reopening an explicit user action and archiving a user-authorized operation. ADR-014 does **not** establish the rest of this rule. The restrictions on confirming, cancelling, working-status changes and creation status are new in this proposal. ADR-014 is unchanged.  
**Open questions (raised by this proposal; where an owner design direction has since answered one, it is recorded beneath it):**
- (a) **Delayed execution of human decisions.** Whether delayed execution is allowed in the MVP; how both the human decision-maker and the executing actor are recorded; which re-checks apply at execution (decision still current, decider still authorized, commitment still in the expected status); whether standing instructions (for example, recurrence or automatic archiving) are forbidden by default; and how a decision is prevented from being executed more than once. See STATE_TRANSITIONS §5.3 (X1–X5).
  - *Owner design direction (2026-12-15):* X1 (delayed execution) and X4 (standing instructions) are answered by Decisions 7 and 8. Still open: X2 (recording both the human decision-maker and the executing actor) and X3 (execution-time re-checks), which may become unnecessary for the MVP under Decision 7 but are not resolved; and X5 (repeat safety, including a retry of the same request), deferred to Stage 8.
- (b) **Question B.** If 0.70–0.89 confidence results become commitments at `needs_review`, either the Worker creates at `detected` and then moves to `needs_review` (within this rule), or this ADR adds "create at `needs_review`" as a third permitted Worker operation. If they stay as candidates, no change is needed.
  - *Owner design direction (2026-12-15):* confidence is a routing signal, not a permission. Score ≥ 0.90 and every automatic-capture condition passes: the Worker may create a Commitment directly at `detected`, without a stored Candidate (Option A). 0.70 ≤ score < 0.90: retained as a Commitment Candidate for human review. Score < 0.70: no Commitment is created; retained as an unconfirmed Commitment Candidate. Missing, invalid or out-of-range score: no automatic capture; retained as an unconfirmed Commitment Candidate. A score of 0.90 or above never overrides a mandatory review condition; if any applies, the result is retained as a Commitment Candidate. Automatic capture is not promotion and creates or implies no human Review Decision; a human may confirm a Candidate regardless of its score. The Worker therefore never creates at `needs_review`, and Decision 1 needs no third operation. Technical details (required fields, provenance and audit content, repeat-safety, duplicate check) remain open; see STATE_TRANSITIONS §6.4.
- (c) **MCP enforcement.** The MCP status-change capability must reject every transition the caller is not permitted to make. Designed in the MCP-contract stage of M1; ADR-014 open point (b), which covers only `completed`, may need to be revisited.
- (d) **Recurrence (Stage 2 Question F).** Who creates occurrences and at what status. Decision 6 rules out a scheduler or system creating occurrences at `confirmed` on its own.
  - *Owner design direction (2026-12-15), Stage 2 Question F and Decision 8 (X4):* a Recurrence Series cannot grant standing authority for future human-authorized actions in the MVP. An authorized human must independently initiate each action requiring human authority; each occurrence is created by an authorized human through a direct creation action. A Recurrence Series remains a recurrence rule and template, and may support pre-filled occurrence forms and reminders; it cannot authorize automatic occurrence creation, and no scheduler, Worker or background service may create recurrence occurrences on the basis of the series. Standing authorization from a series (F-2) is not adopted. Remaining recurrence details stay open. See STATE_TRANSITIONS §11.

**Reason:** Applies least privilege and no self-escalation (AUTHORITY_ENVELOPE §2 #1, #3) to commitment status, keeps confirmation and cancellation as human decisions, and gives the shared domain logic a single, testable rule.  
**Consequences if confirmed:**
- Domain-model question U10 is answered: no actor may make a direct `detected` → `confirmed` transition (T2) in the MVP; a `detected` Commitment is confirmed only by an authorized human through T1 then T3 with a commitment-review *confirm* Review Decision (Decision 2). The domain model is updated only with owner approval.
- AUTHORITY_ENVELOPE §4 is unchanged until the M1 design is folded into the governing documents. Writing this restriction into the envelope is a permission change under AUTHORITY_ENVELOPE §11 (written proposal, impact review, owner approval, new version, enforcement tests, previous version retained). Decisions 7–8 also affect AUTHORITY_ENVELOPE §5 (background jobs) and §10 (scheduler) at fold-in, under the same §11 change control.
- REVIEW_CONTRACT §7 would gain an initiator rule at fold-in, and its listed `detected` → `confirmed` transition would be narrowed to reflect the T2 rule (Decision 2), with owner approval. Owner direction (F5, 2026-12-15): Stage 2 approval does not itself amend REVIEW_CONTRACT §7; the narrowing is a separate, controlled amendment after Stage 2 approval, under the applicable change-control procedure (not yet established; whether AUTHORITY_ENVELOPE §11 applies to REVIEW_CONTRACT amendments is open under ADR-023 requirement 6), and the existing wording remains unchanged until that amendment is approved (STATE_TRANSITIONS §2).
- Enforcement is server-side in the shared domain logic used by both the API and the MCP server (ADR-014 consequences; ADR-011), with tests for every forbidden transition.
- **Dependent milestone:** M2 (shared domain logic: lifecycle and permission decisions). Under ADR-018 #2 this ADR must be confirmed or replaced before M2 starts. M3 (MCP enforcement) and M4 (Worker) also rely on it.
- Selects no technology; ADR-005 to ADR-010 remain Proposed. Does not approve the Stage 2 draft, start M2 or authorize implementation.

**Update (2026-12-16):** The project owner confirmed this ADR, reflecting the owner-approved Stage 2 directions already recorded in it, and on the same date approved `docs/design/STATE_TRANSITIONS.md` (version 0.12.1, recorded as 1.0.0) as the M1 Stage 2 specification (see its §2 owner-approval record). The headings "Proposed decision" and "Consequences if confirmed" keep their original wording as a record. Confirmation does not resolve the remaining open questions: X2 (deferred to Stage 4 and Stage 7), X3 (deferred to Stage 8) and X5 (Stage 8) under open question (a), and MCP enforcement under open question (c). It does not amend AUTHORITY_ENVELOPE, REVIEW_CONTRACT, DOMAIN_MODEL or any other governing document; those amendments remain separate controlled tasks. Whether AUTHORITY_ENVELOPE §11 applies to REVIEW_CONTRACT amendments remains open under ADR-023 requirement 6, and ADR-023 remains Proposed. It does not approve M1, authorize M2 or authorize implementation.

## ADR-023 — M2 Entry Condition: Governing-Document Alignment of Commitment Transitions

**Status:** Proposed (2026-12-16). Not confirmed. Recorded at the project owner's request as a proposal; the owner has not approved it. Nothing in this ADR is in force until the owner confirms it.  
**Update (2026-12-16, ADR-024):** the owner directed that ADR-023's alignment requirements are prerequisites before M4 instead of M2, provided no other approved governing rule requires them earlier. Until they are met, implementation follows STATE_TRANSITIONS 1.0.0 and ADR-022. The text below is retained unchanged as the historical proposal.\
**Context:** The governing documents and the M1 Stage 2 draft disagree about one commitment status transition. REVIEW_CONTRACT §7 lists `detected` → `needs_review` or `confirmed`, so a direct `detected` → `confirmed` transition (T2) is permitted, and AUTHORITY_ENVELOPE §4 lets the Worker "Update internal status" at A1. The approved domain model (DOMAIN_MODEL 1.0.0, §5.2) keeps T2 as an open recommendation tied to U10. The Stage 2 draft (`docs/design/STATE_TRANSITIONS.md`, not approved) makes direct T2 invalid for every actor, with the owner's approved design direction (ADR-022 Decision 2). Under the owner's F5 direction (STATE_TRANSITIONS §2; ADR-022 consequences), Stage 2 approval does not itself amend REVIEW_CONTRACT §7; the amendment is a separate, controlled task. The roadmap's M2 section (DEVELOPMENT_ROADMAP §2) lists deliverables and an exit gate but no entry conditions.  
**Existing approved rules (not changed by this ADR):**
- M1 must be completed and approved before any application code is written; each milestone starts only after explicit owner approval (CLAUDE.md §15 rules 1 and 8; DEVELOPMENT_ROADMAP §2, M1 exit gate; ADR-011).
- When documents conflict, the affected implementation stops and the conflict goes to the owner for a decision (CLAUDE.md §4.1).
- Every deferred decision is resolved before the milestone that depends on it (ADR-018, principle confirmed).
- ADR-022 must be confirmed or replaced before M2 starts (ADR-022 consequences, under ADR-018 #2).
- F5: Stage 2 approval establishes the T2 design direction but does not amend REVIEW_CONTRACT §7, whose existing wording remains unchanged until a separate amendment is approved (STATE_TRANSITIONS §2).

**Proposed decision (requirements before M2 begins):**
1. M1 must be completed and formally approved before M2 begins.
2. The Stage 2 state-transition specification must be formally reviewed and approved before M2 begins.
3. The REVIEW_CONTRACT §7 amendment for the T2 rule must be formally reviewed and approved before M2 begins.
4. Any necessary alignment of the approved `DOMAIN_MODEL.md` must be completed through owner approval and a controlled version update before M2 begins.
5. The governing design documents must be consistent with one another about permitted commitment status transitions before M2 begins.
6. The applicable change-control procedure for amendments to REVIEW_CONTRACT must be established before its §7 amendment is prepared for approval. Whether the AUTHORITY_ENVELOPE §11 procedure applies to REVIEW_CONTRACT amendments is unresolved (open question (a)).
7. Recording this ADR does not approve M1, the Stage 2 specification, ADR-022 or M2, and does not authorize implementation or any runtime activity.
8. `AUTHORITY_ENVELOPE.md` §4 must be amended through its formal §11 change-control procedure and approved before M2 begins. The amendment must explicitly narrow the Worker's independent status-changing authority to the approved operations (N1 and T1, as set by the approved Stage 2 specification and ADR-022 Decision 1) and must not imply authority to perform other human-authorized status transitions. It must remain consistent with the approved Stage 2 specification and REVIEW_CONTRACT as amended under requirement 3. This amendment does not resolve the separate question of which actor executes a recorded human decision (X2).

These are entry conditions: prerequisites that must be met before M2 may begin. Meeting them does not by itself start or authorize M2, which still requires explicit owner approval (CLAUDE.md §15 rule 8).

**Reason:** The governing documents permit direct T2, while the Stage 2 draft prohibits it for every actor. Starting M2, which builds the shared lifecycle and permission logic, while that contradiction remains risks implementing behaviour inconsistent with the intended approved design. CLAUDE.md §4.1 already requires implementation to stop when governing documents conflict, and ADR-022 already requires confirmation or replacement before M2; this ADR states the full set of alignment prerequisites in one place.  
**Open questions:**
- (a) **Change control for REVIEW_CONTRACT.** AUTHORITY_ENVELOPE §11 governs changes to the envelope itself (permissions, external side effects, data access or approval rules). REVIEW_CONTRACT has a change history but no change-control section of its own. Whether the §11 procedure (written proposal, impact or threat review, owner approval, new version, enforcement tests, previous version retained) also applies to the REVIEW_CONTRACT §7 amendment, or another procedure applies, is not established. This ADR does not decide it.
- (b) **Roadmap reference.** Following the ADR-011 and ADR-018 pattern, the roadmap's M2 section could reference this ADR once it is confirmed. No roadmap change is made by this ADR.

**Consequences if confirmed:**
- M2 may not begin until requirements 1–6 and 8 are met and the owner explicitly approves the start of M2.
- The REVIEW_CONTRACT §7 amendment, the AUTHORITY_ENVELOPE §4 amendment, and any domain-model alignment become explicit pre-M2 tasks, each needing its own owner approval.
- REVIEW_CONTRACT, AUTHORITY_ENVELOPE, DOMAIN_MODEL and DEVELOPMENT_ROADMAP are unchanged by this ADR.
- Does not confirm ADR-022, approve the Stage 2 draft or approve M1, and does not resolve X2, X3 or the status of a merged-away commitment.

## ADR-024 — M1 completion, just-in-time design and M2a authorization

**Status:** Confirmed by project owner (2026-12-16)\
**Context:** The owner wants working, tested software as early as possible. M1 produced the approved domain model (`docs/design/DOMAIN_MODEL.md` 1.0.0) and state-transition specification (`docs/design/STATE_TRANSITIONS.md` 1.0.0, ADR-022). The remaining M1 deliverables are implementation details that are better designed, tested and documented in the milestone that first needs them.\
**Decision:**
1. **M1 is complete and approved.** Its approved design outputs are DOMAIN_MODEL 1.0.0 and STATE_TRANSITIONS 1.0.0. `docs/design/WORKSPACE_ISOLATION.md` remains a draft; the owner decisions already recorded in it stand, and its open questions (including W-2 Question A) are settled when workspace transfers are built.
2. **Just-in-time design.** The remaining M1 deliverables are designed in the milestone where they are first required, as part of that milestone's implementation, rather than as separate design documents beforehand: database schema and migrations (M2, as Alembic migrations); shared domain logic (M2); repository structure and runtime version verification (M2a, recorded in `pyproject.toml` and `uv.lock`); API contracts (M2, as the FastAPI-generated OpenAPI schema plus tests); human authentication and authorization (M2, before the real-authentication step; deferred decision #1 is resolved first); MCP contracts and MCP client authentication (M3); Worker and scheduler service identities (M4 and M7); idempotency and outbox (the first milestone that needs retry-safe processing, at the latest M4). Documentation is created or updated only where it records an approval or is needed to run, test or maintain the implementation.
3. **PostgreSQL is confirmed** as the operational database (ADR-005).
4. **FastAPI and Pydantic are confirmed** as the backend API framework and validation library.
5. **ADR-023 timing.** ADR-023's alignment requirements (the REVIEW_CONTRACT §7 T2 amendment, the AUTHORITY_ENVELOPE §4 narrowing and any domain-model alignment) are prerequisites before M4 instead of M2, provided no other approved governing rule requires them earlier. Until they are met, implementation follows the stricter approved rules: STATE_TRANSITIONS 1.0.0 and ADR-022 (direct T2 is rejected; non-human Actors may perform only N1 and T1).
6. **M2a — local walking skeleton is authorized:** Python backend scaffolding; PostgreSQL in Docker Compose for local development; Alembic migrations for users, actors, workspaces, memberships, commitments, commitment versions, review items, review decisions and audit events; a shared domain package (the eight statuses, the approved transition table and actor rules, derived overdue); FastAPI endpoints to create a manual commitment (N3), list commitments in one workspace, apply a status transition and read history; automated unit and integration tests.
7. **Development identity.** M2a uses a local development identity in place of real authentication. It is strictly local: it is off unless explicitly enabled in local configuration, it refuses to run outside the local development environment, it is never a production authentication mechanism, and it is replaced by real authentication later in M2.
8. All previously approved domain, workspace-isolation, state-transition and human-authority rules are preserved.
9. M2a does not include the frontend, the MCP server, the AI Worker, Gmail, Calendar or any external action.
10. Nothing is committed or pushed without separate owner approval.

**Reason:** Prioritize executable, tested functionality while keeping every approved authority and isolation rule.\
**Consequences:**
- `DEVELOPMENT_ROADMAP.md` records M1 as complete and M2a as authorized; `CLAUDE.md` and `docs/project/README.md` are updated to match.
- ADR-019 open design points (a)–(f) are resolved during M2a implementation and recorded in the project's dependency files.
- The M2 exit gate is unchanged. M2 work after M2a, and every later milestone, still requires explicit owner approval.
- Any design choice that would change an approved rule, an authority boundary or a confirmed decision still requires owner approval and a recorded decision.

## ADR-025 — M2b Commitment Review Workflow: source records, review opening and capture requirements

**Status:** Confirmed by project owner (2026-12-16); capture condition 7 deferral confirmed by project owner (2026-12-17, item 6)\
**Context:** M2b implements the commitment review workflow on top of M2a (ADR-024). Three points were not settled by the approved rules: where Candidates and automatically captured commitments get their source and run provenance before Gmail (M6) and the Worker (M4) exist; when a commitment review is opened for a `needs_review` commitment (the review-opening gap, STATE_TRANSITIONS §12.1 E8); and which fields automatic capture requires (STATE_TRANSITIONS §6.4, "Not decided").\
**Decision:**
1. **D1 — Minimal source records.** M2b adds the minimum records for Gmail connections, Gmail Source Items and Worker Runs, as local provenance and test records only. They do not authorize Gmail API access, OAuth, credential storage, Gmail synchronization, real Worker execution or MCP integration.
2. **D2 — Commitment-review opening.**
   - T1 (`detected` → `needs_review`) opens one commitment-review Review Item in the same action.
   - T16 reopening a never-confirmed `cancelled` commitment into `needs_review` opens one commitment-review Review Item in the same action.
   - At most one commitment-review Review Item may be open per commitment.
   - Reopening a previously confirmed `cancelled` commitment into `confirmed` opens no Review Item.
   - The approved same-action create-and-resolve patterns (T2-b and C1, STATE_TRANSITIONS §7, §10) are not extended to any other transition.
3. **D3 — Automatic-capture requirements.** Automatic capture (N1) requires a non-empty title; a valid Source Item belonging to the same workspace; a valid confidence score of at least 0.90; and no mandatory-review flags. A missing deadline is allowed and is recorded explicitly as absent. A missing, invalid or out-of-range score never qualifies. Mandatory-review flags always override confidence. All other conditions in STATE_TRANSITIONS §6.4 remain mandatory.
4. **M2b scope** (authorized): Commitment Candidates recorded by the Worker actor only; candidate review with the outcomes *promote* (N4), *not a commitment* (explanation required) and *defer*; Worker-only automatic capture (N1) as shared service functions with no public HTTP endpoint; commitment review with the outcomes *confirm* (T3), *reject or cancel* (T4) and *defer*; the approved T2-b and C1 same-action paths; a workspace-scoped review queue; human-facing API endpoints for these. Database constraints enforce review subjects, workspace integrity, one promotion per Candidate and at most one open commitment review per commitment.
5. Not in M2b: MCP, the AI Worker or any LLM, Gmail API access, OAuth or synchronization, Calendar, the frontend, scheduled automation, production authentication, deployment, external-action approvals, standing instructions or delayed execution, and Stage 8 repeat-safety or recovery guarantees.
6. **Correction — capture condition 7 deferred to Stage 8** (owner decision 2026-12-17, after the final M2b correctness audit). D3's statement that all other STATE_TRANSITIONS §6.4 conditions remain mandatory is qualified for condition 7 only, as follows.
   - **Preserved M2b capture requirements.** All approved automatic-capture requirements remain in force: a non-empty title; a valid Source Item belonging to the same workspace; a valid confidence score of at least 0.90; no mandatory-review flags; a missing deadline represented explicitly as absent; and every other applicable approved condition in STATE_TRANSITIONS §6.4, except condition 7 as deferred below. A missing, invalid or out-of-range score still never qualifies, and mandatory-review flags still override confidence.
   - **Stage 8 deferral.** M2b does not guarantee repeat-safe processing of the same Source Item. M2b does not implement duplicate detection or duplicate-conflict routing for repeated capture. Reprocessing the same Source Item may produce duplicate records in M2b. Repeat-safe reprocessing and duplicate-conflict handling under capture condition 7 are deferred to Stage 8.
   - This deferral does not authorize a future Worker or integration to assume repeat safety. No other approved condition is removed or weakened.

**Reason:** Lets the full human review workflow run and be tested end to end with real provenance records, without building integrations early.\
**Consequences:**
- The other review outcomes (*correct details*, *request clarification*, *mark duplicate / link*), duplicate-conflict reviews and reconsideration of resolved reviews remain later work.
- Exact re-processing idempotency and the duplicate check before capture (STATE_TRANSITIONS §6.4, condition 7 and its open technical details) remain Stage 8 matters and are not implemented in M2b (item 6).
- M3 and later milestones still require explicit owner approval.

## ADR-026 — Authentication provider: Auth0 (ADR-018 decision #1)

**Status:** Confirmed by project owner (2026-12-18)\
**Context:** ADR-018 requires the authentication provider (deferred decision #1) to be resolved before the milestone that implements authentication (M2). Because the decision materially affects architecture and security, it is recorded as a separate ADR (ADR-018, Decision 2).\
**Decision:**
1. Auth0 is the identity provider for LoopCloser AI. Auth0 authenticates human users and issues their access tokens; each human identity maps to exactly one LoopCloser User by the provider's stable subject identifier.
2. Auth0 also issues the AI Worker's separate machine identity, which maps only to the non-human Worker Actor, never to a User, and carries no workspace membership; the Worker acts only within the explicit workspace context of an authorized operation (AUTHORITY_ENVELOPE §5) and never makes human-only decisions (ADR-014, ADR-017).
3. Each protected service (the REST API and, later, the MCP server) has its own audience and verifies every token's signature, issuer, audience, expiry and required claims.
4. Authentication never grants access by itself: LoopCloser alone decides authorization, checks workspace membership on every relevant request and MCP tool call, and keeps Personal and Professional workspaces isolated.

**Not decided by this ADR:**
1. The human account model and token lifetimes. These require a separate security ADR before M2 authentication is implemented.
2. Whether any test-only identity remains after ADR-024 #7's required replacement.
3. The Worker's authentication mechanism, triggering, permissions and workspace binding. These must be decided before M3, consistent with ADR-017 (g) and the approved authority model.
4. Scheduler and System identities, which remain subject to decision #9.
5. MCP protocol, SDK and client-registration choices, which remain subject to decision #7.

**Reason:** Uses established authentication (SECURITY §3), provides a machine identity separate from user identity (SECURITY §3), and supports the issuer, audience and expiry validation required by SECURITY §5 and MCP_SERVER_REQUIREMENTS §7, while LoopCloser keeps sole authority over workspace access.\
**Consequences:**
- ADR-024 #7 is unchanged: the local development identity is replaced by real authentication later in M2.
- ADR-014, ADR-015, ADR-017 (including open points (g) and (h)), AUTHORITY_ENVELOPE and STATE_TRANSITIONS are unchanged. The Worker's permitted status transitions and other capabilities remain as approved there.
- No Auth0 account, tenant, application or secret is created by this ADR. Implementing M2 authentication requires separate owner approval after the security ADR in "Not decided" item 1.
- Decisions #7 and #9 remain open.

## ADR-027 — Human account model and human access-token policy (M2 authentication)

**Status:** Confirmed by project owner (2026-12-18): "I approve ADR-027 as written, including the documented MFA limitation."\
**Context:** ADR-026 (confirmed 2026-12-18) makes Auth0 the identity provider and requires a separate security ADR for the human account model and token lifetimes before M2 authentication is implemented (ADR-026, Not decided item 1), and leaves open whether any test-only identity remains after ADR-024 #7 (item 2). This ADR resolves those two items. M2 implements authentication and authorization for the REST API; the authentication UI is M5; nothing is deployed before M8 (DEVELOPMENT_ROADMAP).\
**Approved constraints this ADR builds on (unchanged):** ADR-026 items 1–4; ADR-024 #7 (the development identity is replaced by real authentication later in M2); SECURITY §3; AUTHORITY_ENVELOPE §5; ADR-014, ADR-015, ADR-017, ADR-022.\
**Decision:**
1. **Sign-in method.** Human users sign in only through Auth0's Google connection, configured with LoopCloser's own Google OAuth client in each Auth0 tenant; Auth0 developer keys are never used beyond initial local testing. Allowed callback URLs are exact. Other connections require a new ADR.
2. **Registration and provisioning.** Authentication never creates a LoopCloser User, Actor or membership. An authenticated identity not linked to an active User receives 403 `account_not_provisioned`. Users and memberships are created and identities linked only by owner-run administrative commands executed locally with database access, never through an API endpoint. Provisioning never finds or links a User by email.
3. **MFA.** (a) Policy: every human account must use multi-factor authentication. (b) Enforcement: on the current Auth0 Free plan LoopCloser cannot verify that MFA was performed, so it is not technically enforced. (c) Operational requirement: the owner keeps Google 2-Step Verification enabled on the Google account used to sign in. (d) Prerequisite: Auth0-enforced MFA (a paid plan) is decided and in place before a second human user is provisioned or before production (M8), whichever comes first.
4. **Identity mapping.** An identity is the exact pair (token issuer, `sub`), stored separately in an identity record that always belongs to one User. The pair is unique permanently; in the MVP a User has at most one active identity. Identity records are never deleted; unlinking is recorded. Email changes at the provider do not affect the mapping. A different sign-in method or `sub` is a new identity, linked only by decision 5's procedure.
5. **Linking procedure, including the existing development User.** The owner-run link command takes a freshly issued access token (hidden input, never logged or stored), validates it with the REST API's validator, and takes the issuer and `sub` only from the validated token. It requires the target User ID explicitly, shows the User and their workspaces, requires confirmation, refuses if the identity is already linked or the User has an active identity, and records an audit event as the System Actor marked owner-run. Existing memberships, Actors and history are unchanged. The `X-Dev-User` mechanism is removed from the application (ADR-024 #7).
6. **Automated tests.** The application trusts one issuer and JWKS, set only through configuration; it refuses to start outside the test environment without an HTTPS issuer and an audience. Automated tests replace the signing-key source only inside the test code (dependency override), using locally generated keys and a non-resolvable test issuer such as `https://test-issuer.invalid/`. No application setting, environment variable or module can load test keys; tests run only against the test database. This is not a sign-in method. Local development uses a separate non-production Auth0 tenant.
7. **Access tokens (REST API).** Accepted only for the REST API's audience: RS256 only, verified against the tenant JWKS (cached; re-fetched once on an unknown key ID); exact issuer; audience; `exp` (and `nbf` if present) with at most 60 seconds' clock-skew leeway; `sub` required. Client-credentials (machine) tokens are rejected, and no machine application is authorized for this audience. Token claims never grant workspace access or roles. Access-token lifetime for this audience is 1 hour for M2 local use, reviewed before M5 and before M8.
8. **Authorization and revocation.** Every request resolves the identity to an active User and checks, in the database, that the User is not disabled and that membership exists for the requested workspace. Authorization results are never cached. Disabling a User (403 `account_disabled`) or removing a membership takes effect on the next request even while a token is unexpired. Disabling is reversible, audited, and keeps the User's Actor, memberships and history. Blocking the user in Auth0 is complementary, not the primary control.
9. **M5 rules.** The frontend keeps tokens server-side and never in browser-readable storage; refresh tokens, if used, have rotation and reuse detection; logout ends the application session and the Auth0 session and revokes the refresh token. Session and refresh-token lifetimes are decided in M5.
10. **Security controls.** Invalid or missing tokens return 401 without detail. Tokens, authorization headers and key material are never logged. Provisioning, linking, unlinking, disabling and re-enabling are audit events. Token validation needs no secrets. If Auth0 is unavailable, no fallback sign-in exists (fail closed). Auth0's default attack protections stay enabled.

**Consequences:**
- One migration (identity records; a User disabled marker); `current_user` replaced; the dev-identity tests replaced by token, configuration and revocation tests; existing test fixtures stop using the email-based header; one JWT validation library added (installation needs owner approval); manual M2 API use needs a way to obtain a real token, chosen during implementation.
- This ADR does not authorize implementation, Auth0 or Google configuration, or dependency installation; each needs separate owner authorization.

**Risks and limitations:** MFA unverifiable until a paid plan; anyone with a Google account can create an Auth0 profile (LoopCloser denies access); a stolen token is usable for up to 1 hour unless the User is disabled; account recovery depends on Google; the Auth0 tenant region, which holds email and name, is chosen at tenant creation.

**Not decided by this ADR:** decision #2; the paid Auth0 plan; M5 session, refresh-token and logout values; the Worker's authentication, permissions and workspace binding (ADR-017 (g); before M3); Worker Run recording granularity (ADR-017 (h)); scheduler and system identities (#9); MCP choices (#7); model selection and cost limits (#8); the Auth0 tenant region (with #4 and #5); API rate limiting beyond Auth0's protections.

**Sources:** [Auth0 pricing](https://auth0.com/pricing); [Google amr](https://developers.google.com/identity/siwg/security-bundle); [Auth0 amr/step-up](https://auth0.com/docs/secure/multi-factor-authentication/step-up-authentication/configure-step-up-authentication-for-web-apps); [sign-up limits](https://support.auth0.com/center/s/article/Is-it-possible-to-implement-an-invitation-flow-using-Auth0-organizations-while-disabling-sign-up-on-a-connection); [dev keys](https://auth0.com/docs/authenticate/identity-providers/social-identity-providers/devkeys); [verified-email linking](https://dev.auth0.com/docs/manage-users/user-accounts/user-profiles/verified-email-usage); [user profile](https://auth0.com/docs/users/user-profile-structure); [JWKS](https://auth0.com/docs/secure/tokens/json-web-tokens/json-web-key-sets); [token lifetime](https://auth0.com/docs/secure/tokens/access-tokens/update-access-token-lifetime); [blocking](https://support.auth0.com/center/s/article/Does-blocking-a-user-end-their-session); [refresh rotation](https://auth0.com/docs/secure/tokens/refresh-tokens/configure-refresh-token-rotation); [client-credentials token](https://auth0.com/docs/api/authentication/client-credential-flow/get-token).

## Open decisions before implementation

1. Exact authentication provider and account model. Provider: resolved by project owner (2026-12-18), Auth0 (ADR-026). Human account model: resolved by project owner (2026-12-18) in ADR-027; membership beyond owner provisioning remains open under item 2.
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
| 1.13.0 | 2026-12-15 | Added ADR-022 (commitment status-transition authority), status Proposed |
| 1.14.0 | 2026-12-15 | ADR-022: owner-approved non-human actor scope recorded as Decisions 5–6 (all non-human actors restricted; the two permitted operations belong to the Worker only; trusted domain logic may execute a specific recorded human decision); open questions (a) and (d) added for delayed execution and recurrence; status remains Proposed |
| 1.15.0 | 2026-12-15 | ADR-022: owner design direction for Stage 2 Question B recorded under open question (b) (confidence routing; direct automatic capture without a stored Candidate; automatic capture is not promotion); status remains Proposed |
| 1.16.0 | 2026-12-15 | ADR-022: owner-approved Decision 7 (X1: no delayed execution of human decisions in the MVP) and Decision 8 (X4: no standing instructions in the MVP) recorded; open question (a) and status line updated to reference them. ADR-022 remains Proposed pending formal confirmation |
| 1.16.1 | 2026-12-15 | ADR-022 wording alignment: recorded the approved T2 restriction, Question (b) confidence-routing direction and Question (d) recurrence direction; clarified the ADR status line, U10 consequences, fold-in references, Decision 6 execution timing reference and open-questions heading. ADR-022 remains Proposed pending formal confirmation |
| 1.16.2 | 2026-12-15 | ADR-022: consequences cross-reference to the owner F5 direction — Stage 2 approval does not itself amend REVIEW_CONTRACT §7; the T2 narrowing is a separate, controlled amendment under the applicable change-control procedure (AUTHORITY_ENVELOPE §11). No change to any decision; ADR-022 remains Proposed |
| 1.17.0 | 2026-12-16 | Added ADR-023 (M2 entry condition: governing-document alignment of commitment transitions), status Proposed; the change-control procedure for REVIEW_CONTRACT amendments recorded as unresolved |
| 1.18.0 | 2026-12-16 | ADR-023: proposed requirement 8 added (AUTHORITY_ENVELOPE §4 amended under §11 change control and approved before M2, narrowing the Worker's independent status-changing authority; X2 not resolved); consequences cross-references updated. ADR-023 remains Proposed |
| 1.18.1 | 2026-12-16 | ADR-023 requirement 8 wording clarifications: the approved Worker operations identified as N1 and T1 (as set by the approved Stage 2 specification and ADR-022 Decision 1); consistency required with REVIEW_CONTRACT as amended under requirement 3. No change to any requirement's scope; ADR-023 remains Proposed |
| 1.18.2 | 2026-12-16 | ADR-022: consequences wording correction (B1) — the change-control procedure for the REVIEW_CONTRACT §7 amendment is no longer named as AUTHORITY_ENVELOPE §11; it is not yet established, and whether §11 applies remains open under ADR-023 requirement 6. No change to any decision; ADR-022 remains Proposed |
| 1.19.0 | 2026-12-16 | ADR-022 confirmed by project owner, together with the approval of the Stage 2 specification (`STATE_TRANSITIONS.md` 1.0.0); status line updated and an update note added (open questions X2, X3, X5 and MCP enforcement remain open; no governing document amended). ADR-023 unchanged and remains Proposed |
| 1.20.0 | 2026-12-16 | Added ADR-024 (M1 complete; just-in-time design of remaining M1 deliverables; FastAPI and Pydantic confirmed; M2a local walking skeleton authorized); ADR-005 confirmed; ADR-023 update note (requirements now before M4) |
| 1.21.0 | 2026-12-16 | Added ADR-025 (M2b: D1 minimal Gmail connection, Source Item and Worker Run records; D2 commitment-review opening on T1 and T16; D3 automatic-capture requirements; M2b scope authorized) |
| 1.21.1 | 2026-12-17 | ADR-025 item 6: capture condition 7 (repeat-safe reprocessing and duplicate-conflict handling) explicitly deferred to Stage 8; all other capture requirements preserved |
| 1.22.0 | 2026-12-18 | Added ADR-026 (authentication provider: Auth0); its status was recorded prematurely as confirmed, and ADR-018 deferred decision #1 and open decision 1 as resolved (corrected in 1.22.1) |
| 1.22.1 | 2026-12-18 | Correction of the premature approval status: ADR-026 changed to Proposed, pending project owner approval; ADR-018 deferred decision #1 and open decision 1 restored to unresolved, referencing Auth0 as the ADR-026 proposal. No owner approval has been given |
| 1.23.0 | 2026-12-18 | ADR-026 (authentication provider: Auth0) confirmed by project owner; ADR-018 deferred decision #1 and open decision 1 marked resolved with a reference to ADR-026; the account model and all five ADR-026 "Not decided" items remain open |
| 1.24.0 | 2026-12-18 | Added ADR-027 (human account model and human access-token policy), confirmed by project owner including the documented MFA limitation; open decision 1 updated to reference it. Decisions #2, #7, #8, #9 and ADR-017 (g) and (h) remain open |
