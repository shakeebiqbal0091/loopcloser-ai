# Commitment State-Transition Specification — LoopCloser AI

**Milestone:** M1 — System Design, Stage 2 (Commitment state transitions)  
**Version:** 1.0.0  
**Status:** Approved by project owner (2026-12-16) as the M1 Stage 2 commitment state-transition specification (see §2). Not a governing document; not yet folded into the governing documents. Does not approve M1, start Stage 3 or M2, or authorize implementation.  
**Baseline:** Approved Stage 1 domain model, `docs/design/DOMAIN_MODEL.md` version 1.0.0 (approved 2026-12-15).  
**Companion decision:** ADR-022 — Commitment Status-Transition Authority (confirmed by project owner 2026-12-16) in `docs/project/DECISIONS.md`.  
**Location rule:** M1 design drafts are kept in `docs/design/` and are folded into the governing documents in `docs/project/` only after owner review and approval (DEVELOPMENT_ROADMAP §2, M1).

---

## 1. Purpose and scope

This document specifies how a **Commitment** moves between its lifecycle statuses: which transitions exist, who may initiate each one, what must be true first, what must be recorded, and how invalid attempts are rejected.

It is **technology-neutral**. It is **not**:
- a database design (no tables, columns or SQL);
- an API or MCP contract (no endpoints, tool schemas or error codes);
- application code;
- a selection or confirmation of any Proposed technology (ADR-005 to ADR-010 remain Proposed).

It covers the status of **Commitments** only. Commitment Candidates, Review Items, Workspace Transfer Proposals and Follow-up Proposals have no lifecycle status (DOMAIN_MODEL §5.1).

## 2. Source of truth and authority hierarchy

**How to read the labels:**

| Label | Meaning |
|---|---|
| **[C]** | Confirmed requirement or decision. Comes from an approved governing document, a Confirmed ADR or the approved Stage 1 domain model; the source is cited. |
| **[D]** | Owner-directed decision for this draft, pending formal confirmation where applicable (for example, through ADR-022). |
| **[R]** | Recommendation by Claude Code. Open to change; not approved. |
| **[?]** | Unresolved question. Must not be treated as decided. |

**Owner approval (2026-12-16).** The project owner approved this document (version 0.12.1, recorded as version 1.0.0) as the M1 Stage 2 commitment state-transition specification. The labels above keep their original meaning as a record of where each rule came from; references to ADR-022 as "proposed" record its status when the draft was written. ADR-022 was confirmed by the project owner on the same date.

*Labels on approval:*
- **[D]** owner-directed decisions are approved.
- **[R]** recommendations are approved as the **Stage 2 baseline** and may be revised by later stages only with project-owner approval. An [R] item tied to an unresolved question remains open until that question is decided.
- **[?]** items remain unresolved.
- The general [R] statement in §13 that "no partial change is kept" is not an atomicity or transaction guarantee. Atomicity, failure handling, transaction boundaries and recovery remain with Stage 8.

*Approved deferrals:*
- **X2** (two-actor provenance, §5.3) is deferred to Stage 4 and Stage 7. Until it is resolved: the human remains the recorded decision-maker; no non-human Actor is recorded as the decision-maker; nothing executes outside the same human-initiated action (X1).
- **X3** (execution-time re-checks, §5.3) is deferred to Stage 8. Until it is resolved: the identity and workspace checks in §5.4 apply at every applied step; the expected-status check in §6.1 item 4 applies at every applied step; no delayed execution is permitted (X1).
- **F17** (status of a merged-away commitment, §6.3, §14) is deferred to Stage 7, together with merge and unmerge mechanics. Until it is resolved: merging does not by itself change the merged-away Commitment's status; any status change must use an existing permitted transition decided by a human; no "merged" status is introduced; no history or records are deleted.

*Change control (B1):* the B1 correction did not decide whether AUTHORITY_ENVELOPE §11 applies to amendments to REVIEW_CONTRACT. That question remains open under ADR-023 requirement 6; ADR-023 remains Proposed.

*Boundaries:* this approval does not amend REVIEW_CONTRACT, AUTHORITY_ENVELOPE or DOMAIN_MODEL; does not resolve the domain-model U-questions; does not resolve ADR-022's remaining open questions, including X2, X3, X5 and MCP enforcement; does not approve M1 as a whole; does not authorize M2; and does not authorize application code, runtime implementation, integrations, deployment or other implementation work. These remain separate controlled tasks requiring their own approval where applicable.

**Order of authority** [C] CLAUDE.md §4.1:
1. PROJECT_BRIEF governs product requirements.
2. AUTHORITY_ENVELOPE governs permitted actions.
3. REVIEW_CONTRACT governs review, the lifecycle and completion verification (§4, §7, §8, §10, §11).
4. Confirmed ADRs in DECISIONS.md, in particular ADR-013 (transfers), ADR-014 (completion authority), ADR-015 (no external-action approvals in the MVP), ADR-017 (one Worker identity) and ADR-021 (Stage 1 decisions).
5. The approved Stage 1 domain model (DOMAIN_MODEL 1.0.0) is the entity baseline.

Where this draft and an approved governing document disagree, the governing document wins until the owner approves a change. **This draft narrows authority; it never widens it.** Nothing here gives the Worker, the scheduler or the system any permission it does not already have.

**Governing-document alignment of the T2 rule (F5)** [D] owner-approved 2026-12-15:
- Stage 2 approval establishes the T2 rule (§4, §7, §13) as an approved design decision for the project.
- Stage 2 approval does **not** amend REVIEW_CONTRACT §7, which still lists `detected` → `confirmed`. Until a separate amendment is approved, the governing contract's existing wording remains formally unchanged.
- After Stage 2 approval, an amendment to REVIEW_CONTRACT §7 is prepared as a separate, controlled fold-in task and reviewed and approved through the applicable change-control procedure (not yet established; whether AUTHORITY_ENVELOPE §11 applies to REVIEW_CONTRACT amendments is open under ADR-023 requirement 6). Only once that amendment is approved is the governing contract considered updated.
- The amendment must distinguish the prohibited direct T2 transition from the permitted creation paths: manual human creation at `confirmed` (N3) and a human candidate-review *Confirm (promote)* decision creating a Commitment at `confirmed` (N4).
- Recording this decision grants no implementation or runtime authority, and no authority to any Actor.

## 3. The eight commitment statuses [C] REVIEW_CONTRACT §7; CLAUDE.md §7.1

| Status | Meaning |
|---|---|
| `detected` | Captured automatically under the REVIEW_CONTRACT §4 routing rules; not yet checked by a human. |
| `needs_review` | Exists as a commitment, but a human must check it. |
| `confirmed` | Accepted as a real commitment. |
| `in_progress` | Work has started. |
| `waiting_on_other` | Blocked on someone else. |
| `completed` | Done. Only an authorized human can set it (ADR-014). |
| `cancelled` | No longer needed. |
| `archived` | Put away; history preserved. |

- No status is added, renamed or removed by this document. [C]
- **Overdue** is derived, not a status: the deadline has passed in the relevant timezone and the commitment is not in a terminal state. [C] REVIEW_CONTRACT §7. A date-only deadline has passed after the end of that date in the workspace's timezone. [R] (DOMAIN_MODEL §5.2)
- **Terminal states** are not defined by REVIEW_CONTRACT §7. [D] Owner-approved 2026-12-15 (Question D): `completed`, `cancelled` and `archived` are terminal for the overdue calculation (§9).
- Responsibility direction (who owes whom) is not a status (DOMAIN_MODEL §4.2). [C]

## 4. Transition table

**Permitted transitions** [C] REVIEW_CONTRACT §7, except T2: [D] owner decision 2026-12-15, a direct `detected` → `confirmed` transition is not available in the MVP. T2 stays in the table only for traceability to REVIEW_CONTRACT §7. The *Initiator* column applies the proposed Question A rule (§5); "Human" means an authorized human user in the commitment's workspace.

| # | From | To | Initiator | Basis |
|---|---|---|---|---|
| T1 | `detected` | `needs_review` | Worker, or Human | [C] REVIEW_CONTRACT §7; [D] Worker permitted (ADR-022, proposed); [C] a user may request review (REVIEW_CONTRACT §4) |
| T2 | `detected` | `confirmed` | **Not available in the MVP** (no Actor) | [C] listed in REVIEW_CONTRACT §7; [D] owner decision 2026-12-15: a direct T2 request is rejected as not permitted (§13). A `detected` commitment is confirmed only through T1 then T3 in one human action, with T3 supported by a commitment-review *confirm* Review Decision (Question C, T2-b, §7). Non-human Actors could never initiate it (ADR-022, proposed) |
| T3 | `needs_review` | `confirmed` | Human only | [C] REVIEW_CONTRACT §7, §11 *confirm*; DOMAIN_MODEL §4.5 commitment review |
| T4 | `needs_review` | `cancelled` | Human only | [C] REVIEW_CONTRACT §7, §11 *reject or cancel*; DOMAIN_MODEL §4.5 |
| T5 | `confirmed` | `in_progress` | Human only | [C] REVIEW_CONTRACT §7; [D] human only (ADR-022, proposed) |
| T6 | `confirmed` | `waiting_on_other` | Human only | [C] REVIEW_CONTRACT §7; [D] human only (ADR-022, proposed) |
| T7 | `confirmed` | `completed` | Human only | [C] REVIEW_CONTRACT §7–§8; ADR-014 #1, #2, #5 |
| T8 | `confirmed` | `cancelled` | Human only | [C] REVIEW_CONTRACT §7; PROJECT_BRIEF FR-02 (the user can cancel); [D] human only (ADR-022, proposed) |
| T9 | `in_progress` | `waiting_on_other` | Human only | [C] REVIEW_CONTRACT §7; [D] human only (ADR-022, proposed) |
| T10 | `in_progress` | `completed` | Human only | [C] REVIEW_CONTRACT §7–§8; ADR-014 |
| T11 | `in_progress` | `cancelled` | Human only | [C] REVIEW_CONTRACT §7; [D] human only (ADR-022, proposed) |
| T12 | `waiting_on_other` | `in_progress` | Human only | [C] REVIEW_CONTRACT §7; [D] human only (ADR-022, proposed) |
| T13 | `waiting_on_other` | `completed` | Human only | [C] REVIEW_CONTRACT §7–§8; ADR-014 |
| T14 | `waiting_on_other` | `cancelled` | Human only | [C] REVIEW_CONTRACT §7; [D] human only (ADR-022, proposed) |
| T15 | `completed` | `confirmed` (reopened) | Human only | [C] REVIEW_CONTRACT §7 ("explicit user action with an audit event"); [D] target `confirmed` (Question D, §9) |
| T16 | `cancelled` | `confirmed` if it was confirmed at some earlier point; otherwise `needs_review` (reopened) | Human only | [C] REVIEW_CONTRACT §7; [D] targets (Question D, §9). A never-confirmed commitment becomes `confirmed` only through T3 |
| T17 | `completed` or `cancelled` | `archived` | Human only | [C] REVIEW_CONTRACT §7 ("user-authorized operation"); PROJECT_BRIEF §6 excludes "silent archival"; [D] eligibility (Question D, §9) |

**Creation (entering the lifecycle).** REVIEW_CONTRACT §7 lists transitions between statuses; how a commitment *first* gets a status is set by REVIEW_CONTRACT §4 and PROJECT_BRIEF FR-02.

| # | Created at | Initiator | Basis |
|---|---|---|---|
| N1 | `detected` | Worker | [C] REVIEW_CONTRACT §4 (automatic internal capture at 0.90–1.00 when all required fields and evidence rules pass); AUTHORITY_ENVELOPE §4 "Create internal commitment" (A1); [D] the Worker's only permitted creation status (ADR-022, proposed); [D] created directly, without a stored Candidate (Question B, Option A, §6.4) |
| N2 | `needs_review` | Not the Worker | [D] Question B (§6.4): results in the 0.70–0.89 band, and results with a mandatory review condition, are retained as Candidates, so the Worker never creates a Commitment at `needs_review`. A Commitment reaches `needs_review` only through T1 |
| N3 | `confirmed` — **manually created** commitment | Human | [C] PROJECT_BRIEF FR-02 (manual creation); [D] starts at `confirmed`, direct human creation action, no Review Decision (Question E, §6.5) |
| N4 | `confirmed` — commitment **promoted from a candidate** by a human `Confirm (promote)` decision | Human | [C] DOMAIN_MODEL §4.5 candidate review; [D] starts at `confirmed`, decided by the candidate-review Review Decision (Question E, §6.5) |
| N5 | `confirmed` — **recurrence occurrence** | Human | [C] DOMAIN_MODEL §4.4 (series produces occurrences); [D] created only by an authorized human user through a direct creation action, linked to its series, no Review Decision; no scheduler, system process or Worker creates occurrences (Question F, §11) |

**Not permitted** [C] REVIEW_CONTRACT §7 (they are not in the list) — examples that matter in practice:
- `detected` → `cancelled` directly (see Question C, §10).
- `detected` → `confirmed` directly (T2): [D] not available in the MVP (owner decision 2026-12-15); use T1 then T3 in one human action (§7).
- `detected` or `needs_review` → `in_progress`, `waiting_on_other` or `completed`.
- Any status → `detected`.
- `confirmed`, `in_progress` or `waiting_on_other` → `needs_review`.
- `archived` → any status: `archived` is final (REVIEW_CONTRACT §7 defines no exit; [D] Question D, §9).
- `detected`, `needs_review`, `confirmed`, `in_progress` or `waiting_on_other` → `archived` ([D] Question D: archiving only from `completed` or `cancelled`).

**Not a transition:**
- *Remain under review* (`needs_review`, REVIEW_CONTRACT §7) — the outcomes *defer*, *request clarification* and *correct details* leave the status unchanged. [C] REVIEW_CONTRACT §11; [R] interpretation
- A workspace-transfer decision does not by itself change status. [C] REVIEW_CONTRACT §11; ADR-013
- A completion recommendation never changes status. [C] ADR-014 #4

## 5. Actor permissions

### 5.1 Actors [C] DOMAIN_MODEL §4.1

- **Human user** — a User acting through their human Actor, with a Workspace Membership in the commitment's workspace. Which membership roles may perform which transitions depends on open decision #2 (U2) and is designed in Stage 4. [?]
- **Worker** — the single logical AI Worker identity (ADR-017).
- **Scheduler** and **system** — the other non-human Actors.

### 5.2 Question A — the Worker's status authority [D] (owner-directed; formal record ADR-022, Proposed)

**Proposed rule:**
1. The Worker may **create a Commitment at `detected`** (N1), only under the REVIEW_CONTRACT §4 conditions.
2. The Worker may **move a Commitment from `detected` to `needs_review`** (T1).
3. **Every other commitment status transition requires a decision by an authorized human user** in the commitment's workspace. In particular, the Worker cannot:
   - confirm (T3), including confirming a `detected` commitment through T1 then T3 (§7); the direct T2 transition is not available to any Actor in the MVP and is rejected (§13);
   - cancel (T4, T8, T11, T14);
   - move between working statuses (T5, T6, T9, T12);
   - complete (T7, T10, T13);
   - reopen (T15, T16);
   - archive (T17).
4. The Worker may discover and assess completion evidence and recommend completion, but cannot make the completion decision (§8).

[D] Question F (owner-approved 2026-12-15, §11): the Worker cannot create a recurrence occurrence or a Recurrence Series; it may only flag that an extracted result appears recurring.

**What is already confirmed and what is new:**

| Restriction | Already required by | New under the proposed rule |
|---|---|---|
| No `completed` by the Worker | [C] ADR-014 #1, #2, #5; REVIEW_CONTRACT §7–§8 | — |
| No reopening by the Worker | [C] REVIEW_CONTRACT §7 ("explicit user action") | — |
| No archiving by the Worker | [C] REVIEW_CONTRACT §7 ("user-authorized"); PROJECT_BRIEF §6 | — |
| No confirming, cancelling or working-status changes by the Worker | Not established by any confirmed source | [D] ADR-022 (proposed) |
| Worker may create only at `detected` | Not established by any confirmed source | [D] ADR-022 (proposed) |

ADR-014 restricts **completion** only; it does **not** establish the rest of this rule.

**Relationship to AUTHORITY_ENVELOPE.** AUTHORITY_ENVELOPE §4 allows the Worker to "Update internal status" at A1 ("Allowed with history; excludes setting `completed`"). The proposed rule is a **narrower project-level restriction** within that permission: it removes Worker permissions and adds none, consistent with AUTHORITY_ENVELOPE §2 #1 (least privilege) and #3 (no self-escalation). The envelope itself is unchanged; writing the restriction into it later is a permission change under AUTHORITY_ENVELOPE §11 (see ADR-022 consequences).

### 5.3 Non-human actor scope (Question A-S) [D] owner-approved 2026-12-15

**Owner decision, 2026-12-15** (Stage 2 design direction; formal record ADR-022, Proposed): the restriction applies to **all non-human Actors** — the AI Worker, the scheduler, and any system or background service identity.

> **Non-human status authority.** No non-human Actor — the AI Worker, the scheduler, or any system or background service identity — may decide a commitment status. The only status operations a non-human Actor may perform on its own are: (1) the Worker may create a Commitment at `detected`, under the REVIEW_CONTRACT §4 conditions for automatic capture; and (2) the Worker may move a Commitment from `detected` to `needs_review`. The scheduler and system identities have no status operations of their own. Every other status transition requires a decision by an authorized human user in the commitment's workspace. Trusted domain logic may carry out such a decision only as the recorded execution of that specific decision, under the safeguards in this section. Carrying out a human decision does not make the executing Actor the decision-maker, and gives it no authority to choose, alter, repeat or extend the transition.

**Who holds the two permitted operations** [D]:

| Actor | Create at `detected` (N1) | `detected` → `needs_review` (T1) | Any other status change |
|---|---|---|---|
| AI Worker | Yes, under REVIEW_CONTRACT §4 | Yes | No |
| Scheduler | No | No | No |
| System / background service identities | No | No | No |
| Authorized human user | No (humans create at `confirmed`, §6.5) | Yes (a user may request review) | Yes, as permitted in §4 |

**Deciding a status versus executing a human decision** [D]:

| | Independent status decision (forbidden for every non-human Actor beyond N1 and T1) | Execution of a specific, recorded human decision (permitted for trusted domain logic) |
|---|---|---|
| Who chooses the target status | The non-human Actor | An authorized human, in a recorded decision |
| Trigger | The Actor's own judgement, a model output, a timer, a confidence score or source content | One specific human decision |
| What the executor may do | — | Apply exactly that transition, to exactly that commitment, once, within the same human-initiated action (X1, below) |
| Decision-maker on record | — | The human |

Existing support [C]: AUTHORITY_ENVELOPE §2 #1, #3 and #8; §5 (background jobs use "a narrowly scoped service identity and explicit workspace context"); §4 ("Execute an approved workspace transfer", only after explicit human approval) as a precedent for executing a human decision; PROJECT_BRIEF §6 (no "autonomous commitments on behalf of the user", no "silent archival"); ADR-014 #2, #9; ADR-017; DOMAIN_MODEL §4.5. Monitoring, reminders, notifications and reports change no status (overdue is derived), so scheduled monitoring needs no status authority. [C] REVIEW_CONTRACT §7

**Safeguards for executing a human decision.** Established [C]:
- The authorization is a recorded Review Decision by an authorized User; a model's statement that a user approved is not authorization. DOMAIN_MODEL §4.5; AUTHORITY_ENVELOPE §2 #6, §6
- Execution runs in the commitment's workspace with explicit workspace context. AUTHORITY_ENVELOPE §5
- A Review Item has exactly one subject, and a Review Decision records at most one Commitment Version. DOMAIN_MODEL §4.5, §7 (approved baseline)
- Anything without valid authorization is rejected and leaves the record unchanged. REVIEW_CONTRACT §7; AUTHORITY_ENVELOPE §2 #8, §9 (see §13)
- The authorization is an ordinary Review Decision, not an external-action approval record. ADR-015; ADR-021 #4

**X1 — No delayed execution of human decisions in the MVP** [D] owner-approved 2026-12-15 (formal record ADR-022 Decision 7, Proposed):
- **Decision.** An authorized human decision must be applied as part of the same human-initiated action in which it is made. It cannot be stored, queued or scheduled for execution after that action has ended. Earlier authorization does not authorize later execution. An action requiring human authority needs an authorized human decision at the time the action is performed.
- **Same human-initiated action.** This is not defined as a single HTTP request, database transaction, API call or process execution. How a human-initiated action is represented and processed is decided in the relevant later M1 design stages.
- **Scope.** Human-authorized operations in the MVP, including: commitment status transitions requiring human authority; manual Commitment creation requiring human authority; Candidate promotion; Review Decisions; workspace-transfer approvals and execution; and other human-authorized operations covered by the existing authority model. It applies to every non-human Actor that might otherwise execute a human decision later, including the Worker, the scheduler, background services and system identities.
- **Permitted.** Trusted domain logic may carry out a specific recorded human decision within the same human-initiated action. Multi-step operations such as T1 followed by T3 (T2-b, §7) and C1 (§10) remain valid when they form one human-initiated action. Reminders, notifications, reports and derived overdue status remain permitted. Monitoring, follow-up preparation, completion recommendations and pre-filled occurrence forms remain permitted. These permitted activities do not independently decide or authorize a human-controlled action.
- **Prohibited.** Storing, queueing or scheduling a human decision for execution after the human-initiated action has ended; a Worker, scheduler, background service or system identity executing a human decision later; treating an earlier human authorization as continuing authority.
- **Failure.** If a decision cannot be completed as part of the human-initiated action, no later background execution is authorized. Any partial effects and recovery requirements must follow the separately defined transaction and recovery rules. No atomicity guarantee is introduced by this decision. Transaction atomicity, failure handling and recovery mechanics remain deferred to Stage 8 (§12, §12.2).
- **Consequences.** Approved workspace transfers must be executed as part of the approving human-initiated action, subject to the later Stage 3 design. X2 and X3 may become unnecessary for the MVP if their only purpose is to support delayed execution; they are not marked resolved (owner review needed). X5 remains deferred to Stage 8; a retry of the same request must be considered under the separately approved idempotency and recovery design. Future delayed execution requires a separate ADR and AUTHORITY_ENVELOPE §11 change control.

**X4 — No standing instructions in the MVP** [D] owner-approved 2026-12-15 (formal record ADR-022 Decision 8, Proposed):
- **Decision.** No instruction, setting, preference, memory or Recurrence Series may independently authorize future actions that require human authority, whether repeated or triggered by a condition. Each action requiring human authority needs its own authorized human decision.
- **Scope.** Human-authorized MVP actions and all non-human Actors.
- **Permitted.** A Recurrence Series may provide templates and pre-fill information. The system may remind users that occurrences are due. Notification Preference and Preference Memory may influence reminders, notifications and preparation. Read-only source synchronization remains permitted under its existing authorization. Registered scheduler jobs may perform monitoring, reminders and reports. The Worker's independently permitted operations N1 and T1 remain governed by Question A (§5.2); they are not delegated human authority.
- **Prohibited.** Automatic creation of Recurrence Series occurrences; automatic or scheduled archiving, cancelling, confirming, reopening, completing or transferring; rules such as "always confirm items from sender X"; using a preference or memory as permission; deriving Worker, scheduler or system authority from a Recurrence Series or setting; treating a continuing instruction as authorization for future human-controlled actions.
- **Consequences.** Question F's human-only occurrence creation rule (§11) is unchanged. F-2 remains unadopted. The §9 no-automatic-archiving rule is unchanged. Future exceptions require a separate ADR, threat review and AUTHORITY_ENVELOPE §11 change control. No new authority type is created.

**Relationship between X1 and X4.** They are two separate decisions implementing the same principle — human authority is exercised by an authorized human at the time of the action — for different cases. X1 prohibits carrying one human decision forward for later execution. X4 prohibits continuing authority that could trigger repeated or condition-based actions, including actions that might otherwise occur immediately after a condition is detected.

**Still unresolved** [?] (not decided by the A-S, X1 or X4 approvals):
- **X2 — Two-actor provenance.** How a version and its audit event record both the human decision-maker and the executing Actor. A Commitment Version currently records one Actor (DOMAIN_MODEL §4.4). Related to Question H and Stage 7.
- **X3 — Execution-time re-checks.** Whether, at execution, the decision must still be current (not superseded, DOMAIN_MODEL §4.5), the decider must still be an authorized member, and the commitment must still be in the expected status. AUTHORITY_ENVELOPE §6 #8 requires re-checks only for external (A3) actions.
- X2 and X3 may become unnecessary for the MVP under X1, if their only purpose is to support delayed execution. Whether to record them as not needed is an owner decision; they remain open.
- **X5 — Repeat safety.** How a decision is prevented from being executed more than once, including a retry of the same request. Stage 8.

Recurrence is not among these unresolved items: [D] Question F (§11) decides that only an authorized human creates each occurrence (F-4, refined). No recurrence-specific review type or authority is introduced, and standing authorization from a series (F-2) is not adopted for the MVP. The remaining recurrence details are listed in §11.

### 5.4 Workspace and identity conditions for every transition [C]

- The initiator must be authenticated and authorized for the **commitment's workspace**; a model-supplied workspace identifier is not proof of access. AUTHORITY_ENVELOPE §5
- A transition never reads or changes records in another workspace. DOMAIN_MODEL §6; ADR-013 #9
- When identity, workspace or policy cannot be verified, the transition is denied. AUTHORITY_ENVELOPE §2 #8, §9
- Source content is untrusted and cannot authorize a transition (for example, an email saying "mark this done"). CLAUDE.md §8.3; AUTHORITY_ENVELOPE §8

## 6. Preconditions and validation rules

### 6.1 Common preconditions (every transition)

1. The transition is in the permitted list (§4). [C] REVIEW_CONTRACT §7
2. The initiator is permitted for that transition (§5). [C] for `completed`, reopening and archiving; [D] for the rest (ADR-022, proposed)
3. Workspace and identity conditions hold (§5.4). [C]
4. The commitment's current status is the expected *from* status at the moment of the change; if it has changed since the initiator looked at it, the request is rejected rather than applied to a different state. [R]
5. A reason is recorded. [C] REVIEW_CONTRACT §10 ("actor, timestamp and reason")

### 6.2 Specific preconditions

| # | Preconditions | Labels |
|---|---|---|
| N1 | All automatic-capture conditions in §6.4 hold (score ≥ 0.90, required fields and evidence rules, no mandatory review condition, extraction, deadline, provenance and duplicate rules, Gmail source in the same workspace). Otherwise the result is retained as a Candidate. | [C] REVIEW_CONTRACT §4, §5; [D] Question B (§6.4) |
| N2 | Not used by the Worker (Question B, §6.4). | [D] |
| N3 | An authorized human user in the workspace creates the Commitment directly; it is marked as manually entered and claims no external source. No Review Item or Review Decision. | [C] PROJECT_BRIEF FR-02; AUTHORITY_ENVELOPE §5; [D] Question E (§6.5) |
| N4 | An authorized human records a `Confirm (promote)` decision in a candidate review; the new Commitment's first Version references that decision and keeps the candidate's source provenance. | [C] DOMAIN_MODEL §4.4, §4.5; REVIEW_CONTRACT §5; [D] Question E (§6.5) |
| N5 | An authorized human user in the workspace creates the occurrence directly, linked to its series; the form may be pre-filled from the series template, and any derived deadline shows its basis before saving. No Review Decision. | [C] DOMAIN_MODEL §4.4; CLAUDE.md §7.3; [D] Question F (§11) |
| T1 | A mandatory human-review condition is found (REVIEW_CONTRACT §4), or a user requests review. The reason names the condition. | [C] REVIEW_CONTRACT §4; [R] reason |
| T3 | A human *confirm* decision in a commitment review (DOMAIN_MODEL §4.5). A `detected` commitment is confirmed through T1 then T3 in one human action (§7). | [C] T3; [D] T2-b path (2026-12-15) |
| T2 | None: a direct T2 request is rejected as not permitted (§13). | [D] owner decision 2026-12-15 |
| T4 | A human *reject or cancel* decision in a commitment review. | [C] REVIEW_CONTRACT §11; DOMAIN_MODEL §4.5 |
| T5, T6, T9, T12 | A human user action on the commitment. No Review Item is required. | [D] human only; [R] no Review Item |
| T7, T10, T13 | A completion-confirmation Review Decision with outcome *confirm* by an authorized human (§8). | [C] ADR-014; DOMAIN_MODEL §4.6 |
| T8, T11, T14 | A human user action to cancel. | [C] PROJECT_BRIEF FR-02; [D] human only |
| T15, T16 | An explicit user action to reopen, with a reason. For T16 the target depends on whether the commitment was ever `confirmed` (§9). | [C] REVIEW_CONTRACT §7, §10; [D] targets (Question D) |
| T17 | A user-authorized archive action, with a reason, on a `completed` or `cancelled` commitment. The archived version records the prior status. | [C] REVIEW_CONTRACT §7, §10; [D] eligibility (Question D) |

### 6.3 Changes that are not status transitions [R]

- Correcting details (title, deadline, people, priority) creates a new Commitment Version but does not change status. [C] REVIEW_CONTRACT §10 (versioning); [R] status unchanged
- Linking a duplicate candidate to an existing commitment does not change the commitment's status. [R]
- The effect on status of **merging two existing commitments** is not defined by REVIEW_CONTRACT §6 ("Merging must preserve all source links and history"). [?] (§14)

### 6.4 Confidence routing and automatic capture (Question B) [D] owner-approved design direction, 2026-12-15

**Owner decision, 2026-12-15** (design direction; the technical details listed at the end of this section are not decided). Confidence is a routing signal, not a permission (PROJECT_BRIEF §10). The bands below apply the initial heuristic thresholds of REVIEW_CONTRACT §4 and close the gap between 0.89 and 0.90.

| Extraction confidence score | Routing |
|---|---|
| **score ≥ 0.90**, and every automatic-capture condition passes | Eligible for **automatic capture**: the Worker creates a Commitment directly at `detected` (Option A, below) |
| **score ≥ 0.90**, but any mandatory review condition applies, or any other automatic-capture condition fails | Retained as a **Commitment Candidate** for human review; no Commitment is created |
| **0.70 ≤ score < 0.90** | Retained as a **Commitment Candidate** for human review |
| **score < 0.70** | No Commitment is created; retained as an **unconfirmed Commitment Candidate** |
| **Missing, invalid or out-of-range score** | No automatic capture; retained as an **unconfirmed Commitment Candidate** |

Boundary behaviour: exactly 0.70 is a Candidate for human review; any score from 0.70 up to but not including 0.90 (including 0.89 and values between 0.89 and 0.90, such as 0.895) is a Candidate for human review; exactly 0.90 is eligible for automatic capture if every condition passes.

**Mandatory review conditions override confidence** [D]; [C] REVIEW_CONTRACT §4 ("regardless of score"). A score of 0.90 or above never overrides them; if any applies, the result is retained as a Candidate. The Worker therefore never creates a Commitment at `needs_review` (N2 is not used by the Worker).

**Automatic-capture conditions** — all must hold; each comes from an existing requirement:
1. Score ≥ 0.90, valid and within range. [D]
2. All required fields and evidence rules pass. [C] REVIEW_CONTRACT §4
3. None of the REVIEW_CONTRACT §4 mandatory review conditions applies: ambiguous or contradictory deadline; unclear and material ownership; uncertain workspace classification; a suspected duplicate with conflicting details; a consequential action; an incomplete or unavailable source; a user request for review. [C]
4. Extraction rules are met; no invented owner, deadline, recipient, completion or source. [C] REVIEW_CONTRACT §3; CLAUDE.md §7.2
5. Deadline rules are met; ambiguity is surfaced, not silently resolved. [C] REVIEW_CONTRACT §9; CLAUDE.md §7.3
6. Source provenance is preserved. [C] REVIEW_CONTRACT §5
7. Exact re-processing of the same source is idempotent, and uncertain or conflicting duplicate matches go to review. [C] REVIEW_CONTRACT §6
8. The source is a **Gmail** item from a connection owned by the same workspace; Calendar events never create commitments or candidates. [C] ADR-013 #1–#3; ADR-021 #1; DOMAIN_MODEL §6
9. Source content grants no authority. [C] CLAUDE.md §8.3; AUTHORITY_ENVELOPE §8

**Option A — direct automatic capture** [D]:
- When conditions 1–9 hold, the Worker creates the Commitment **directly at `detected`** (N1). **No Commitment Candidate is stored** for that extraction result.
- The Commitment retains the existing required extraction and source provenance, including extraction confidence and the extraction run. [C] REVIEW_CONTRACT §2, §5
- Like every creation, it produces a Commitment Version and an Audit Event (§12). [C]
- The approved domain model is unchanged: a source-derived Commitment is not required to have a Candidate, and the Candidate ↔ Commitment relationship (*promoted* or *linked*) is unaffected. DOMAIN_MODEL §4.4 (approved)

**Automatic capture is not promotion** [D]:
- **Promotion** means only an authorized human's *confirm* decision in a candidate review (DOMAIN_MODEL §4.5). Automatic capture is never described or recorded as promotion.
- Automatic capture **does not create or imply a human Review Decision**. No Review Item or Review Decision is recorded for it. [D]; [C] DOMAIN_MODEL §4.5 (Review Decisions are made only by humans); ADR-022 Decision 5 (Proposed)
- The automatically captured Commitment stays at `detected` until a human decides otherwise, or the Worker moves it to `needs_review` (T1). The Worker cannot confirm it (§5).

**Human review of Candidates** [D]: a human may review and confirm a Candidate **regardless of its confidence score**, including Candidates below 0.70 and those with missing or invalid scores, through the candidate review outcomes in DOMAIN_MODEL §4.5. A human-promoted Candidate becomes a Commitment at `confirmed` (Question E, §6.5).

**Not decided by this direction** [?]:
- The exact list of *required fields* for automatic capture (REVIEW_CONTRACT §2 lists commitment fields but not which are required for capture).
- Detailed provenance and audit-event content for automatic capture (for example, the recorded reason and how the Worker Run is referenced; related to Question H (§12.1), Question I (§12.2) and Stage 7).
- Repeat-safety: how re-extracting the same source item is prevented from creating a second Commitment or a Candidate alongside it (Stage 8).
- The exact duplicate check before capture (against existing Commitments and Candidates in the same workspace).
- Whether clarification is requested for Candidates below 0.70 (REVIEW_CONTRACT §4 allows "request clarification or retain as an unconfirmed candidate").
- How the routing is recorded in the schema (Stage 7) and enforced (Stage 8).

### 6.5 Starting status of human-created commitments (Question E) [D] owner-approved 2026-12-15

**Owner decision, 2026-12-15** (Question E — Starting status of human-created commitments):

1. **Manual creation** (N3): an authorized human user in the workspace may create a Commitment directly at `confirmed`. This is a direct human creation action; no Review Item or Review Decision is created. The Commitment is marked as manually entered and must not claim an external source (PROJECT_BRIEF FR-02). Its first Commitment Version records the human as actor, with a reason, and an Audit Event records it.

2. **Promotion** (N4): when an authorized human records a `Confirm (promote)` decision in a candidate review, a Commitment is created at `confirmed`. The candidate-review Review Decision is the human decision; the new Commitment's first Version references it, the Candidate is linked as `promoted from`, and the Commitment keeps the candidate's source provenance. A human may promote a Candidate regardless of its confidence score; the Worker cannot promote.

3. Neither path is automatic capture: automatic capture creates a Commitment at `detected` without a stored Candidate or Review Decision (§6.4). No new review type, status, transition or entity is introduced.

## 7. Human review and confirmation rules

- **Review Decisions are made only by authorized humans**, never by the Worker, the scheduler or the system. [C] DOMAIN_MODEL §4.5; ADR-013 #6; ADR-014 #5
- **Commitment review** applies to commitments in `needs_review`; its outcomes are confirm (T3), correct details, request clarification, mark duplicate / link, reject or cancel (T4), and defer. [C] DOMAIN_MODEL §4.5; REVIEW_CONTRACT §11
- **Confirming a `detected` commitment** [D] owner-approved 2026-12-15 (T2-b): DOMAIN_MODEL §4.5 defines no review type whose subject is a `detected` commitment. An authorized human confirms a `detected` commitment through one user action that records two permitted steps: `detected` → `needs_review` (T1, user-requested review), then `needs_review` → `confirmed` (T3) through a commitment-review *confirm* Review Decision, created and resolved in the same action. Each step creates its own Commitment Version and Audit Event. [D] Owner decision 2026-12-15: a direct `detected` → `confirmed` request (T2) is not available in the MVP and is rejected as not permitted (§13). The supported path is T1 followed by T3 within one human action, with a commitment-review *confirm* Review Decision. This rule concerns an existing `detected` commitment only; it does not affect manual creation at `confirmed` (N3) or promotion of a Candidate (N4) (§6.5), and gives no non-human Actor any authority. The approved domain model is unchanged; the pattern matches its direct-user-completion mechanism (DOMAIN_MODEL §4.6). Confirming and rejecting a captured commitment therefore both leave a human Review Decision.
- **Confidence grants no confirmation authority.** No score, however high, lets a non-human Actor confirm. [C] DOMAIN_MODEL §5.3; REVIEW_CONTRACT §4
- **A human may confirm a Candidate regardless of its confidence score.** Automatic capture is not promotion and creates no Review Decision (§6.4). [D] Question B
- **Mandatory review conditions override any score.** [C] REVIEW_CONTRACT §4
- **Reconsidering a resolved review** adds a new decision that supersedes the previous one; it never undoes earlier changes. Any reversal happens only through permitted transitions, with new versions. [C] DOMAIN_MODEL §4.5. Who may reconsider, and when: [D] Question G, below.
- These checkpoints are ordinary human review, not the deferred external-action approval workflow, and they do not use its approval error codes. [C] ADR-015 #3; ADR-021 #4

**Supersession and reconsideration (Question G)** [D] owner-approved 2026-12-15:

1. **Reopening does not supersede a completion decision.** A completion decision is a Review Decision on a completion-confirmation Review Item, and a decision can be superseded only by a later decision on the same Review Item (DOMAIN_MODEL §4.5). Reopening is a direct user action (§9), so the earlier completion decision remains unchanged and historically valid. A Commitment's current status always comes from its latest Commitment Version, not from the resolution of an earlier Review Item.
2. **Completing a reopened Commitment again** requires a new completion-confirmation Review Item and a new human Review Decision (ADR-014; §9). Earlier evidence may be cited again; the new decision records the evidence and verification method it relies on.
3. **Reconsideration** is a new Review Decision on the same resolved Review Item that supersedes its current decision; earlier decisions are never edited or removed. It is permitted only where the current decision changed nothing:
   - *mark not a commitment* (candidate review);
   - *keep separate* (duplicate conflict);
   - *reject / insufficient evidence* (completion confirmation).

   The new outcome takes effect immediately, within the reconsidering user's action, only if the subject's present state still permits it.
4. A decision that already changed something (*confirm* or *promote*, *reject or cancel*, *mark duplicate / link*, *link / merge*, or *confirm completion*) is not reconsidered on the same Review Item. It is reversed only through permitted lifecycle transitions or a new Review Item, each creating new versions.
5. Any authorized human user in the subject's workspace may reconsider, not only the original reviewer. An explanation is required. The Worker, scheduler and system cannot reconsider or start a reconsideration.
6. A Review Item whose current decision is *defer* or *request clarification* remains open; a later decision on it is not a reconsideration.
7. Reconsideration of workspace-transfer decisions is left to Stage 3.

**Audit treatment** of reconsideration and supersession: §12.1, point 5 (Question H).

**Resolved Review Item versus current Commitment status:** the current resolution of a Review Item describes that review only. It never sets or overrides a Commitment's current status, which always comes from the latest Commitment Version (rule 1).

**Still open** [?]: which membership roles may reconsider (open decision #2, U2); unlink or unmerge mechanics after *link / merge* (Stage 3, Stage 7); reconsideration of transfer decisions (Stage 3, U1, U14); whether any time limit applies to reconsideration; whether evidence cited by an earlier completion decision is marked as previously used (Stage 7); whether *correct details* resolves a Review Item (U11, Stage 7); audit event types for supersession (U17, Question H). U16 and U17 in the approved domain model are not marked resolved.

## 8. Completion evidence and completion decisions

[C] ADR-014; REVIEW_CONTRACT §8; DOMAIN_MODEL §4.6:
- Only an authorized human may produce `completed` (T7, T10, T13), through a **completion-confirmation Review Decision** with outcome *confirm*.
- The Worker may discover and associate possible evidence, and may create a Completion Recommendation explaining it. **Neither changes status.**
- *Reject or insufficient evidence* leaves the status unchanged.
- A message saying work is done, a generated reminder, a draft, a model assertion or an elapsed deadline is **not** completion evidence.
- Calendar events may be attached as potential evidence but never prove completion by themselves. [C] ADR-021 #1
- **Direct user completion** (ARCHITECTURE Flow E) still produces a completion-confirmation Review Decision by that user. [C] DOMAIN_MODEL §4.6 (mechanism [R])
- The completed version records the confirming user, time, evidence references, verification method and any review result. [C] REVIEW_CONTRACT §8
- Evidence is optional for a human confirmation: "explicit user confirmation" is itself acceptable evidence. [C] REVIEW_CONTRACT §8
- Any future deterministic verification must not grant the Worker completion authority. [C] ADR-014 #9
- **After reopening**, the earlier completion decision remains unchanged in history; completing the commitment again requires a new completion-confirmation Review Item and a new human Review Decision. [D] Question G (§7)

## 9. Reopening and archiving

**Owner decision, 2026-12-15** (Question D) [D], applying REVIEW_CONTRACT §7 [C] ("reopened only through an explicit user action with an audit event"; "any eligible record → `archived` through a user-authorized operation"):

**Reopening** (T15, T16):
1. Reopening is a decision of an authorized human user in the commitment's workspace; no non-human Actor may decide it (§5.3). Each reopening requires a reason, a new Commitment Version and an Audit Event. [C] REVIEW_CONTRACT §7, §10; [D]
2. **Reopening `completed`** returns the commitment to `confirmed`. Completing it again requires a new human completion decision; the earlier one does not count again, and reopening does not supersede it (Question G, §7). [D]; [C] ADR-014
3. **Reopening `cancelled`** returns the commitment to `confirmed` only if it was `confirmed` at some earlier point in its history. [D]
4. **Reopening a never-confirmed `cancelled` commitment** (for example, one rejected as a false positive under C1, or cancelled from `needs_review` through T4) returns it to `needs_review`. It becomes `confirmed` only when an authorized human confirms it through a commitment review (T3), as in T2-b. [D]
5. A commitment may be reopened more than once. Earlier decisions, versions and evidence remain in its history. [D]; [C] DOMAIN_MODEL §4.5 ("superseding is not undoing")

**Archiving** (T17):
6. Archiving is a decision of an authorized human user in the commitment's workspace, with a reason, a new Commitment Version and an Audit Event. [C] REVIEW_CONTRACT §7, §10; [D]
7. Archiving is permitted **only from `completed` or `cancelled`**. A commitment in any other status must first be completed or cancelled. [D]
8. The archived version records the status from which the commitment was archived. [D]
9. **`archived` is final** in the MVP: an archived commitment cannot be reopened or changed. [D]; [C] REVIEW_CONTRACT §7 defines no exit from `archived`
10. No automatic or scheduled archiving is permitted. [D]; [C] PROJECT_BRIEF §6 ("silent archival" excluded). [D] X4 (§5.3, owner-approved 2026-12-15) also prohibits standing instructions in the MVP, including automatic or scheduled archiving.

**Audit:** reopening and archiving are recorded as *commitment status changed* events with their required reasons (§12.1).

**Terminal states:** for the overdue calculation, `completed`, `cancelled` and `archived` are terminal. A reopened commitment whose deadline has passed is overdue again. [D]; [C] REVIEW_CONTRACT §7

**Still open** [?]: reason categories for reopening and archiving (Question H, Stage 7); retention and deletion of archived records (open decision #4, U3); transfer of archived commitments (Stage 3). Reopening or archiving a recurrence occurrence is not open: each occurrence follows these rules as a separate Commitment and does not affect its series or any other occurrence (Question F, §11 rules 6–7). U9 in the approved domain model is not marked resolved.

## 10. Cancellation and rejection handling

- **`needs_review` → `cancelled`** (T4): a human *reject or cancel* review outcome. [C]
- **Active commitments** (`confirmed`, `in_progress`, `waiting_on_other`) → `cancelled` (T8, T11, T14): a human user action. [C] PROJECT_BRIEF FR-02; [D] human only
- **Candidates** are not cancelled; a candidate's rejection outcome is *mark not a commitment*, with the reason in the Review Decision's explanation. [C] DOMAIN_MODEL §4.5 (U15 resolved)
- **Rejecting a `detected` commitment** [D] owner-approved 2026-12-15 (Question C, C1): there is no `detected` → `cancelled` transition (REVIEW_CONTRACT §7). An authorized human rejects a `detected` commitment through one user action that records two permitted steps: `detected` → `needs_review` (T1, user-requested review), then `needs_review` → `cancelled` (T4) through a commitment-review *reject or cancel* Review Decision, created and resolved in the same action. Each step creates its own Commitment Version and Audit Event. The reason — for example, that the capture was a false positive, or that the user does not want it tracked — is recorded in the Review Decision's explanation (as for U15). The Worker cannot reject a commitment (ADR-022, proposed). No new status, transition, outcome or review type is introduced, and U8 in the approved domain model is not marked resolved.
- Cancellation preserves the record and its history; nothing is deleted. [C] REVIEW_CONTRACT §10; PROJECT_BRIEF §6
- Rejected completion evidence is not a cancellation; status is unchanged. [C] ADR-014 #6

## 11. Recurring commitments (Question F) [D] owner-approved 2026-12-15

[C] DOMAIN_MODEL §4.4: a Recurrence Series produces separate Commitment occurrences, each with its own deadline, status and completion decision. The existing Recurrence Series entity and its *produces occurrences* relationship are unchanged.

**Owner decision, 2026-12-15** (Question F — Recurring commitments; refined option F-4):

1. A Recurrence Series holds a recurrence rule and a template (DOMAIN_MODEL §4.4). Only an authorized human user in the workspace may create, edit, pause or stop a series. The Worker may flag that an extracted result appears recurring, but cannot create a series.
2. Occurrences are created only by an authorized human user (N5), each through a direct human creation action at `confirmed`, linked to its series. No Review Decision is created.
3. The system may pre-fill the occurrence from the series template and remind the user that an occurrence is due, but it creates no occurrence, decides nothing and changes no record.
4. No scheduler, system process or Worker creates occurrences. F-1 and F-3 are not adopted.
5. Standing authorization from a series (F-2) is not adopted for the MVP. X4 (§5.3, owner-approved 2026-12-15) prohibits it: a Recurrence Series provides templates, pre-fill and reminders only, and grants no permission. Any future exception requires a separate ADR, threat review and AUTHORITY_ENVELOPE §11 change control.
6. Each occurrence is a separate Commitment with its own deadline, status, versions and decisions, and follows all transition rules, including Questions C and D.
7. Completing, cancelling, reopening or archiving one occurrence does not affect the series or any other occurrence.
8. Editing a series affects only occurrences created afterwards; existing occurrences change only through their own human edits.
9. Any derived deadline shows its basis before the human saves it.

**Options considered** (retained for the record):

| Option | How it works | Outcome |
|---|---|---|
| F-1 | The scheduler creates occurrences at `confirmed` on its own | Not adopted: conflicts with §5.3 (ADR-022 Decision 6, proposed). |
| F-2 | A human-confirmed series is a standing authorization; trusted domain logic creates each occurrence at `confirmed` as execution of it | Not adopted for the MVP; prohibited by X1 and X4 (§5.3). Would need a separate ADR changing X1 and X4, plus X2, X3 and X5, a review type for Recurrence Series (DOMAIN_MODEL §4.5 has none), and an exception to "a Review Decision records at most one Commitment Version". |
| F-3 | Each occurrence is created at `detected`; a human confirms it | Not adopted: the Worker's N1 permission covers extraction under REVIEW_CONTRACT §4, not occurrence creation; `detected` means captured automatically under the §4 routing rules (REVIEW_CONTRACT §7). |
| F-4 | The user creates each occurrence; the system only prompts or reminds | **Adopted, refined** as rules 1–9 above. |

**Audit:** creating, editing, pausing or stopping a series is a recommended *recurrence series created or changed* event meaning (E9, [R]); each occurrence is a *commitment created* event (§12.1).

A human-approved recurring instruction (fully defined in advance, executed mechanically, revocable, with recorded provenance) remains distinct from an independent system decision (judgement about whether, what or when). [D] (§5.3) No such instruction is adopted.

**Still open** [?]:
- The Recurrence Series record: whether it has its own status (for example active, paused, ended), versioning and audit (Stage 3, Stage 7).
- Recurrence rule details: format, date-only recurrence, timezone handling, ending by date or count (Stage 7).
- Origin and provenance of occurrences, including whether an occurrence inherits a source link from the series' original commitment (Stage 3).
- Whether an extracted result that appears recurring is routed to a Candidate rather than automatic capture (Question B technical details, §6.4).
- Reminder timing and channel (open decision #6, M7).
- The duplicate warning for occurrences of the same period (Stage 8), and which membership roles may manage a series (open decision #2).
- F-2 as a possible future option, only through a separate ADR changing X1 and X4 (§5.3), together with X2, X3 and X5.
- U6 in the approved domain model is not marked resolved.

## 12. Versioning and audit-event requirements

**For every successful transition (and every creation):**
1. A new **Commitment Version** recording the new and previous status, the initiating Actor, the time and the reason. [C] REVIEW_CONTRACT §10; DOMAIN_MODEL C13
2. At least one **Audit Event** recording when it occurred, the Actor, the workspace, the commitment and the outcome. [C] DOMAIN_MODEL §4.10; PROJECT_BRIEF FR-12
3. Where the transition results from a Review Decision, the version references that decision. [C] DOMAIN_MODEL §7 ("change recorded as"); [R] wording
4. Where the Worker initiates (N1, T1), the version references the Worker Run. [R] Granularity of Worker Runs: [D] Question I (§12.2).
   - Where trusted domain logic executes a human decision (§5.3), the human remains the recorded decision-maker. [D] How the executing Actor is also recorded is unresolved [?] (X2).
5. Conceptually, the status change, its version and its audit event describe one change and refer to one another; a change must not be presented as complete when one of them is missing (PROJECT_BRIEF §5 #10). [R] This draft makes no atomicity or transaction guarantee: how they are recorded together, and how a failure part-way through is detected and recovered, are decided in Stage 8 (§12.2). Whatever the mechanism, records already completed and historical evidence are never erased or rewritten (§12.2 rule 11; DOMAIN_MODEL §4.10).

**Specific requirements:**
- **Completion:** evidence discovery, evidence assessment and the human completion decision are **separate** audit events. [C] ADR-014 #7. Their meanings are set by Question H (§12.1, point 3); exact names and fields are deferred to Stage 7. [D]
- **Reopening:** requires an audit event. [C] REVIEW_CONTRACT §7
- **Audit event meanings and reason requirements:** see §12.1 (Question H). [D]
- Audit Events are append-only; earlier versions and events are never edited or deleted. [C] DOMAIN_MODEL §4.10

### 12.1 Audit event meanings and reasons (Question H) [D] owner-approved 2026-12-15

Owner-approved direction for audit event **meanings** and **reason requirements**. Exact event names, fields, reason categories and storage are decided in Stage 7; enforcement in Stage 8. This direction does not turn the [R] items below into confirmed domain-model requirements, and it introduces no new entity, status, transition, review type or authority.

**1. Audit Events record; they grant nothing.** Audit Events record that something happened; they never grant authority. Each records when it occurred, the Actor, the workspace, the action, the record concerned and the outcome, and references the related Commitment Version, Review Decision or other record rather than copying its text. [C] DOMAIN_MODEL §4.10; PROJECT_BRIEF FR-12; AUTHORITY_ENVELOPE §2 #6, #8; [D] referencing rather than copying

**2. MVP audit-event meanings.** One user action may produce several events. [C] DOMAIN_MODEL §4.10

| Event meaning | Covers | Acting Actor | Label |
|---|---|---|---|
| Commitment created | N1, N3, N4, N5; records the creation path | Worker for N1 (with its Worker Run); human for N3, N4, N5 | [C] version and audit event per creation; [D] one meaning for all paths |
| Commitment status changed | Every transition T1–T17, recording previous and resulting status (each step of C1 and T2-b is its own event) | Human; Worker or human for T1 | [C] REVIEW_CONTRACT §7, §10; DOMAIN_MODEL §4.10 |
| Commitment details changed | Material changes that are not status transitions (§6.3) | Human | [C] REVIEW_CONTRACT §10 |
| Review decision recorded | Every Review Decision, including completion-confirmation and workspace-transfer decisions and reconsiderations (§7) | Human only | [C] DOMAIN_MODEL §4.5, §4.10 |
| Completion evidence discovered or attached | Evidence discovery | Worker or human | [C] ADR-014 #7 |
| Completion recommended | Evidence assessment (Completion Recommendation) | Worker | [C] ADR-014 #4, #7 |
| Workspace transfer proposed; transfer recorded | Workspace Transfer Proposal; Workspace Transfer Record (decisions use *review decision recorded*) | Worker proposes; human approves | [C] ADR-013 #8; DOMAIN_MODEL §4.10. Detail: Stage 3 |
| Review requested (E8) | Creation of a Review Item (for example, a user-requested review, a mandatory-condition T1, a completion-confirmation item) | Human or Worker | **[R] recommended event meaning only** — not a newly mandated domain concept or entity; exact recording requirements open (Stage 7) |
| Recurrence series created or changed (E9) | Creating, editing, pausing or stopping a Recurrence Series (§11) | Human | **[R] recommended event meaning only** — not a newly mandated domain concept or entity; exact recording requirements open (Stage 3, Stage 7) |
| Denied operation | A refused status operation, in particular by a non-human Actor (§13) | The Actor that attempted it | [R] recommended event meaning |

Whether Worker extraction of a Commitment Candidate needs its own *candidate created* event, beyond the Worker Run and provenance records, is unresolved. [?] Stage 7

**3. Completion chain.** Completion keeps three separate events: (a) *completion evidence discovered or attached* — evidence discovery; (b) *completion recommended* — evidence assessment, represented by the Completion Recommendation; (c) *review decision recorded* for a completion-confirmation decision — the human completion decision. When completion is confirmed, a separate *commitment status changed* event records the change to `completed`. [C] ADR-014 #7; DOMAIN_MODEL §4.6, §4.10

**4. Reasons and explanations.** Four kinds of information are kept distinct:
- **Commitment Version reason** — why the record changed. Every Commitment Version records a reason. [C] REVIEW_CONTRACT §10; DOMAIN_MODEL C13
- **Review Decision explanation** — the reviewer's reasoning. Optional in general [C] REVIEW_CONTRACT §11, except where an approved rule requires one.
- **Audit Event description** — what happened and to which record; it references the version or decision instead of repeating its text. [D]
- **Completion evidence reference and verification method** — recorded on the `completed` version; not a reason. [C] REVIEW_CONTRACT §8

A reason may be generated only for actions a non-human Actor is permitted to take (N1: the routing basis; Worker T1: the mandatory review condition), or may be derived from the action itself for routine human actions. A generated reason never stands in for a human-written reason where one is required. [D]

**Human-written reasons or explanations are required only where an approved rule already says so** [D]:
- Reopening (T15, T16) and archiving (T17) require a reason. (§9, Question D)
- Rejecting a `detected` commitment (C1): the reason is recorded in the Review Decision explanation. (§10, Question C)
- *Mark not a commitment*: the reason is recorded in the Review Decision explanation. [D] DOMAIN_MODEL §4.5 (U15)
- Reconsideration requires an explanation. (§7, Question G)

No other human-written reason requirement is introduced; in particular, cancellation in general does not require one beyond the Commitment Version reason. Whether reasons use fixed categories, free text or both is open. [?] Stage 7

**5. Supersession and reconsideration.** A reconsideration is recorded as one *review decision recorded* event for the new decision, which references the decision it supersedes. The superseded decision and its audit events are never changed. If the new decision creates a Commitment or changes status, the resulting *commitment created* or *commitment status changed* event and its version reference the new decision. No event describes an earlier effect as undone by supersession; any reversal appears only as later lifecycle events with their own versions and reasons. [C] DOMAIN_MODEL §4.5, §4.10; [D] Question G (§7)

**6. Provenance.** Human decisions record the actual human Actor. Worker operations (N1, T1) record the Worker as Actor and reference its Worker Run. No Worker, scheduler or system identity gains decision authority through audit records. Recording a separate executing Actor alongside the human decision-maker remains open (X2), as do X3 and X5; X1 and X4 are decided (§5.3). [C] DOMAIN_MODEL §4.1, §4.5; [D] §5.3, X1, X4; [?] X2, X3, X5; Worker Run granularity: Question I (§12.2)

**Still open** [?]: exact event names, fields and the outcome field (Stage 7); reason categories versus free text (Stage 7); a separate *candidate created* event (Stage 7); exact recording requirements for E8 and E9 (Stage 3, Stage 7); whether a Recurrence Series has versions (Stage 3); transfer audit detail (Stage 3, U1, U14); account-level events such as sign-in and connection changes (Stage 3); how evidence links to each completion decision (Stage 7); whether *correct details* resolves a Review Item (U11); recording events together with their versions, repeat safety and denied-operation logging (Stage 8, X5); audit retention (open decision #4, U3). U17 in the approved domain model is not marked resolved.

### 12.2 Worker Run granularity (Question I) [D] owner-approved 2026-12-15

**Owner decision, 2026-12-15** (Question I — option I-2: one Worker Run per capability execution, per workspace). This direction preserves the approved domain model (DOMAIN_MODEL §4.10: a Worker Run is "one run of the AI Worker in one workspace: capability, trigger, model and prompt version, outcome" [C]) and adds no entity, relationship, status, field, Worker identity, scheduler or authority.

**Granularity and identity** [D]:
1. A Worker Run is one execution of **one capability** in **one workspace**. It records the capability, trigger, model version, prompt version and outcome, consistent with the approved domain model. [C] DOMAIN_MODEL §4.10; ADR-017; [D] granularity (ADR-017 (h))
2. An orchestration that executes several capabilities, or the same capability in several workspaces, produces one Worker Run per capability and workspace execution.
3. The **Worker Actor** is the single logical identity acting in every run. [C] ADR-017 #1
4. A **capability** (Commitment Capture, Commitment Monitoring, Follow-up Preparation, Completion Verification) is an attribute of a Worker Run, not a separate Worker identity. [C] ADR-017 #2–#3
5. A Worker Run or its capability grants **no additional authority**. Every run is subject to the existing Worker authority restrictions (§5.2, §5.3; ADR-014; ADR-016; ADR-022, proposed).

**Records and provenance** [D]:
6. One run may produce or affect multiple domain records.
7. Records reference their originating Worker Run. The approved domain model already represents this for Commitment Candidates [C] DOMAIN_MODEL §4.4, §7, and for Completion Recommendations and Follow-up Proposals [C] DOMAIN_MODEL §7. Stage 2 also requires Worker-created Commitment Versions (N1, T1) and automatically captured Commitments to reference their Worker Run (§12 item 4; §6.4; [C] REVIEW_CONTRACT §5). The approved domain model does not yet represent that relationship; how it is represented is a later design decision (Stage 7). [?]
8. Worker Audit Events reference the relevant Worker Run, consistent with Question H (§12.1, point 6).
9. An automatically captured Commitment preserves its extraction provenance, including its Worker Run, without a stored Candidate. [C] REVIEW_CONTRACT §5; [D] Question B, Option A (§6.4)

**Failure and retry — conceptual direction only** [D]:
10. Failed, interrupted and partially completed outcomes must be conceptually distinguishable in a run's outcome.
11. Records already completed before a failure are not conceptually erased merely because the run later fails.
12. A retry is a new Worker Run.
13. Idempotency and retry safety remain requirements. [C] PROJECT_BRIEF §8 (idempotent scheduled jobs; retry with failed-job visibility); MCP_SERVER_REQUIREMENTS (repeated idempotent capture does not duplicate a record)

This section does **not** define transaction boundaries, atomicity guarantees, retry reconciliation, recovery algorithms or other implementation mechanics. These are deferred to **Stage 8** (with X5). [?]

**Still open** [?]: grouping Worker Runs from one orchestration (Stage 7); exact trigger categories and requester provenance for user-requested runs (Stage 7; scheduler triggering and authentication remain ADR-017 (g)); whether a retry references the previous run (Stage 7, Stage 8); whether Worker Run start or finish creates an Audit Event (Stage 7); whether Completion Evidence references a Worker Run (Stage 7); the other open ADR-017 points (a)–(f). U5 in the approved domain model is not marked resolved.

## 13. Invalid-transition rejection

[C] REVIEW_CONTRACT §7: "Invalid transitions must be rejected by domain logic." [C] ADR-014 consequences: enforcement is server-side, in the shared domain logic used by both the API and the MCP server, not in prompts. [C] AUTHORITY_ENVELOPE §2 #8: deny by default.

A request is rejected when:
1. the transition is not in the permitted list (§4); [C] this includes a direct `detected` → `confirmed` request (T2), which is not available in the MVP and is rejected as not permitted. The supported alternative is T1 followed by T3 within one human action, with a commitment-review *confirm* Review Decision (§7). [D] owner decision 2026-12-15
2. the initiator is not permitted for it (§5); [C] for `completed`, reopening, archiving; [D] for the rest (ADR-022, proposed)
3. identity, workspace or policy cannot be verified (§5.4); [C]
4. the commitment is no longer in the expected *from* status (§6.1 item 4); [R]
5. a required decision is missing (for example, no completion-confirmation decision for T7). [C] ADR-014

**On rejection:**
- The commitment, its status and its versions are **unchanged**; no partial change is kept. [C] ADR-014 #6 (completion); [R] general
- No new Commitment Version is created. [R]
- A denied attempt by a non-human Actor is recorded as an Audit Event, because it is security-relevant. [R] (*denied operation*, §12.1)
- A request to move a commitment to the status it already has makes no change and creates no version. [R]
- The rejection says why in plain categories (not permitted, actor not authorized, workspace not authorized, stale status, missing decision). Exact error codes belong to the API and MCP contract stages; the deferred approval error codes are not used. [R]; [C] ADR-015

**MCP enforcement** is designed in the later MCP-contract stage, not here: the MCP status-change capability must reject every transition the caller is not permitted to make. This extends ADR-014 open point (b), which covers only `completed`. [?] (§14)

## 14. Unresolved questions and dependencies

**Stage 2 questions:**

| Q | Question | Domain-model ref | Current position | Status |
|---|---|---|---|---|
| A | Which status changes may the Worker make? | U10 | Owner-directed rule (§5.2). The `detected` → `confirmed` part of U10 is also covered by the owner's T2 decision (row C): no Actor may make a direct T2 transition in the MVP | [D] Pending confirmation of ADR-022. U10 in the domain model is **not** marked resolved |
| A-S | Does the restriction also cover the scheduler and the system? | — | All non-human Actors are restricted; N1 and T1 belong to the Worker only; trusted domain logic may execute a specific recorded human decision (§5.3) | [D] Owner-approved 2026-12-15. Formal record: ADR-022 (Proposed) |
| B | 0.70–0.89 confidence: candidate or commitment at `needs_review`? | U7 | Bands and boundaries, mandatory-condition override, direct automatic capture without a stored Candidate (Option A), automatic capture is not promotion (§6.4) | [D] Owner-approved design direction 2026-12-15. Technical details in §6.4 remain open. U7 in the domain model is not marked resolved |
| C | How is a `detected` commitment rejected? | U8 | C1: T1 then T4 in one user action, reason in the Review Decision explanation; related T2-b: confirmation through T1 then T3 in one user action (§7, §10); a direct T2 request is not available in the MVP and is rejected as not permitted (§4, §13) | [D] Owner-approved 2026-12-15; direct-T2 rule owner-approved 2026-12-15. ADR-022 is not confirmed. U8 and U10 in the domain model are not marked resolved |
| D | Reopen target; archive eligibility; exit from `archived`; terminal states | U9 | Reopen `completed` → `confirmed`; reopen `cancelled` → `confirmed` if ever confirmed, otherwise `needs_review` (then T3); multiple reopenings allowed; archive only from `completed` or `cancelled`, recording the prior status; `archived` final; no automatic archiving; terminal = `completed`, `cancelled`, `archived` (§9) | [D] Owner-approved 2026-12-15. U9 in the domain model is not marked resolved |
| E | Initial status of a manually created commitment (N3) and of a human-promoted Candidate (N4) | — | Both start at `confirmed`; manual creation is a direct human action with no Review Decision; promotion is decided by a candidate-review `Confirm (promote)` Review Decision; neither is automatic capture (§6.5) | [D] Owner-approved 2026-12-15 |
| F | Recurrence behaviour | U6 | Refined F-4: occurrences created only by an authorized human through a direct creation action at `confirmed`, linked to the series, no Review Decision; system may only pre-fill and remind; F-1, F-2 and F-3 not adopted; series edits affect only later occurrences (§11) | [D] Owner-approved 2026-12-15. U6 in the domain model is not marked resolved |
| G | Who may reconsider a resolved review, and when; whether reopening supersedes a completion decision | U16 | Reopening does not supersede the completion decision; re-completion needs a new completion-confirmation Review Item and decision; reconsideration only of no-effect decisions, on the same item, by any authorized human with an explanation; decisions that changed something reversed through lifecycle transitions or a new Review Item; transfers left to Stage 3 (§7) | [D] Owner-approved 2026-12-15. U16 and U17 in the domain model are not marked resolved |
| H | Audit event meanings and reason requirements (including completion audit-event categories) | U17 | Conceptual event meanings; completion chain of three events plus a status-change event; reason and explanation requirements limited to approved cases; reconsideration recorded as a new decision referencing the superseded one; provenance; E8 and E9 recommended only; names, fields, categories and storage deferred to Stage 7 (§12.1) | [D] Owner-approved 2026-12-15. U17 in the domain model is not marked resolved |
| I | Worker Run granularity | U5 | I-2: one Worker Run per capability execution, per workspace; Worker Actor single identity; capability an attribute of the run; no authority from runs; failure and retry direction conceptual only, mechanics deferred to Stage 8 (§12.2) | [D] Owner-approved 2026-12-15. U5 in the domain model is not marked resolved |
| X1 | May a human decision be executed after the human-initiated action ends? | — | No: an authorized human decision is applied as part of the same human-initiated action in which it is made; earlier authorization does not authorize later execution; no atomicity guarantee is introduced; mechanics deferred to Stage 8 (§5.3) | [D] Owner-approved 2026-12-15. Formal record: ADR-022 Decision 7 (Proposed) |
| X4 | May standing instructions authorize future human-controlled actions? | — | No: no instruction, setting, preference, memory or Recurrence Series independently authorizes future actions that require human authority; N1 and T1 remain governed by Question A; F-2 remains unadopted (§5.3) | [D] Owner-approved 2026-12-15. Formal record: ADR-022 Decision 8 (Proposed). X2, X3 and X5 remain open |

**Other open points found while drafting** [?]:
- **Question E technical details (§6.5):** which membership roles may create or promote (open decision #2, U2, Stage 4); whether a manual commitment may later have a *context* link to a source item without claiming a source; enforcing that a suspected duplicate is resolved before promotion (Stage 8); how the candidate's extraction details and confidence are carried onto the Commitment (Stage 7); promoting a Candidate whose workspace classification is uncertain (U1, Stage 3); reason categories for creation (deferred to Stage 7; Question H set no categories, §12.1 point 4).
- **Unconfirmed `detected` commitments in reports:** REVIEW_CONTRACT §12 has no section for captured commitments awaiting a human; whether and where reports list them.
- **Long-unconfirmed `detected` commitments:** whether they trigger reminders (they are not terminal, so they can be overdue; related to Question D and M7).
- **Rejection reason categories:** whether reasons such as "false positive" and "not wanted" are fixed categories or free text (Question H, Stage 7).
- **Automatic-capture technical details (§6.4):** required fields, provenance and audit content, repeat-safety, the duplicate check, clarification for Candidates below 0.70, and their schema and enforcement.
- **Delayed execution and standing instructions (X1–X5, §5.3):** X1 (no delayed execution of human decisions) and X4 (no standing instructions) are owner-approved decisions, 2026-12-15. Still open: X2 two-actor provenance and X3 execution-time re-checks (possibly unnecessary in the MVP under X1; owner review needed); X5 repeat safety, including a retry of the same request (Stage 8).
- **Merging two existing commitments:** what happens to the status of the merged-away commitment (REVIEW_CONTRACT §6). Not a new status; a rule is needed.
- **Human role permissions:** which membership roles may perform which transitions, depending on open decision #2 (U2) and Stage 4.
- **MCP enforcement:** specified in the MCP-contract stage; ADR-014 open point (b) may need revisiting to cover all forbidden transitions, not only `completed`.

**Dependencies on other stages:**
- Stage 3 (workspace isolation and transfers): transfers do not change status [C]; transfer mechanics stay open (U1, U14).
- Stage 4 (identity and permissions): Question A-S, human roles.
- Stage 7 (schema): how status, versions and the commitment `review_state` (U11) are stored.
- Stage 8 (idempotency): repeated requests, scheduler retries; Worker Run transaction boundaries, atomicity, retry reconciliation and recovery (Question I, §12.2).
- Folding into governing documents (after owner approval): AUTHORITY_ENVELOPE §4 (under §11 change control) and REVIEW_CONTRACT §7 (an initiator rule, and the T2 narrowing as a separate controlled amendment after Stage 2 approval; see §2, F5). Neither is changed by this draft.

## 15. Change history

| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-15 | First Stage 2 draft for owner review, based on the approved Stage 1 domain model (1.0.0), REVIEW_CONTRACT §4–§11, AUTHORITY_ENVELOPE and ADR-014. Records the owner-directed Question A rule (pending ADR-022) and keeps the scheduler/system scope and Questions B–I open. Not approved. |
| 0.2.0 | 2026-12-15 | Owner decision recorded: Question A-S approved (Alternative 2) — all non-human Actors restricted, N1 and T1 belong to the Worker only, trusted domain logic may execute a specific recorded human decision (§5.3). Delayed-execution questions X1–X5 added as open; recurrence options F-1 to F-4 listed, Question F still open; U10 and Questions B–I unchanged. Not approved. |
| 0.3.0 | 2026-12-15 | Owner decision recorded: Question B approved as design direction (§6.4) — confidence bands and boundaries (≥ 0.90; 0.70 ≤ score < 0.90; < 0.70; missing, invalid or out-of-range), mandatory review conditions override confidence, eligible results captured directly at `detected` without a stored Candidate (Option A), automatic capture is not promotion and creates no Review Decision, a human may confirm a Candidate regardless of score. Technical details remain open; U7, Question E and Questions C–I unchanged. Not approved. |
| 0.4.0 | 2026-12-15 | Owner decisions recorded: Question C approved (C1 — a `detected` commitment is rejected through T1 then T4 in one user action, with the reason in the Review Decision explanation) and T2-b (a `detected` commitment is confirmed through T1 then T3 in one user action; T2 not used for this). Three related open points added (reports, long-unconfirmed items, reason categories). U8, U10 and Questions D–I unchanged. Not approved. |
| 0.5.0 | 2026-12-15 | Owner decision recorded: Question D approved (§9) — reopen targets (`completed` → `confirmed`; `cancelled` → `confirmed` if ever confirmed, otherwise `needs_review` and T3), multiple reopenings, archiving only from `completed` or `cancelled` with the prior status recorded, `archived` final, no automatic archiving, terminal states. U9 and Questions E–I, X1–X5 unchanged. Not approved. |
| 0.6.0 | 2026-12-15 | Owner decision recorded: Question E approved (§6.5) — manually created Commitments (N3) start at `confirmed` through a direct human creation action with no Review Decision; Commitments created by a human `Confirm (promote)` candidate-review decision (N4) start at `confirmed`; neither is automatic capture. Technical details listed as open; Questions F–I, X1–X5 and the domain-model U-questions unchanged. Not approved. |
| 0.7.0 | 2026-12-15 | Owner decision recorded: Question F approved (§11, refined F-4) — only an authorized human creates, edits, pauses or stops a series; occurrences created only by an authorized human through a direct creation action at `confirmed`, linked to the series, with no Review Decision; the system may only pre-fill and remind; F-1 and F-3 not adopted; F-2 not adopted for the MVP; occurrences independent of the series and each other; series edits affect only later occurrences; derived deadlines show their basis. N5, §5.2, §5.3, §6.2 and §14 updated. U6, X1–X5 and Questions G–I unchanged. Not approved. |
| 0.8.0 | 2026-12-15 | Owner decision recorded: Question G approved (§7) — reopening does not supersede a completion decision; re-completion requires a new completion-confirmation Review Item and human decision; reconsideration permitted only for no-effect decisions (*mark not a commitment*, *keep separate*, *reject / insufficient evidence*) on the same Review Item; decisions that changed something reversed through lifecycle transitions or a new Review Item; reconsideration human-only, by any authorized workspace user, with an explanation; *defer* and *request clarification* remain open; transfer reconsideration left to Stage 3. §8, §9 and §14 updated. U16, U17, X1–X5 and Questions H–I unchanged. Not approved. |
| 0.9.0 | 2026-12-15 | Owner decision recorded: Question H approved (new §12.1) — audit events grant no authority; conceptual MVP audit-event meanings (E8 *review requested* and E9 *recurrence series created or changed* recorded as recommended meanings only; *denied operation* recommended; *candidate created* left open); completion chain of three events plus a separate status-change event; distinct version reasons, decision explanations, audit descriptions and evidence references; human-written reasons only where already approved (reopen, archive, C1 rejection, *mark not a commitment*, reconsideration); reconsideration audit treatment; provenance with X2 open. Cross-references added in §7, §9, §11, §12 and §13; §14 H row widened. U17, X1–X5 and Question I unchanged. Not approved. |
| 0.10.0 | 2026-12-15 | Owner decision recorded: Question I approved (new §12.2, option I-2) — one Worker Run per capability execution, per workspace; single Worker Actor; capability an attribute of the run; runs grant no authority; records and Worker audit events reference their originating run where already supported; failure and retry direction conceptual only, with transaction, atomicity, reconciliation and recovery mechanics deferred to Stage 8. §12 item 4, §12.1 point 6, §14 I row and Stage 8 dependency updated. U5, X1–X5 and ADR-017 (a)–(g) unchanged. Not approved. |
| 0.10.1 | 2026-12-15 | Text corrections from the M1 readiness review; no decision changed: §11 reminder channel cites open decision #6 (was #5); §9 no longer lists reopening and archiving of recurrence occurrences as open (settled by §11 rules 6–7); §14 reason categories for creation marked deferred to Stage 7; §12 item 5 no longer promises atomicity (mechanics deferred to Stage 8); §5.3 recurrence note moved out of the unresolved list. T2 handling, ADR-022, U-questions and X1–X5 unchanged. Not approved. |
| 0.10.2 | 2026-12-15 | Decision clarification — owner decision recorded: a direct `detected` → `confirmed` request (T2) is not available in the MVP and is rejected as not permitted; a `detected` commitment is confirmed only through T1 then T3 within one human action, with a commitment-review *confirm* Review Decision and a separate Commitment Version and Audit Event for each step. No new transition, status, review type, permission or rejection category; N3 and N4 unchanged; no added authority for any non-human Actor. §4 (introduction, T2 row, not-permitted list), §5.2, §6.2, §7, §13 and §14 (rows A and C) updated. ADR-022 not confirmed; U8 and U10 not marked resolved. Not approved. |
| 0.11.0 | 2026-12-15 | Owner decisions recorded: X1 and X4 approved as two separate decisions (§5.3). X1 — no delayed execution of human decisions in the MVP: an authorized human decision is applied as part of the same human-initiated action in which it is made (not defined as a single HTTP request, database transaction, API call or process execution); earlier authorization does not authorize later execution; if a decision cannot be completed as part of that action, no later background execution is authorized, and no atomicity guarantee is introduced (mechanics deferred to Stage 8). X4 — no standing instructions in the MVP: no instruction, setting, preference, memory or Recurrence Series independently authorizes future actions that require human authority; N1 and T1 remain governed by Question A. §5.3 (execution table, X1, X4, relationship, unresolved list), §9 rule 10, §11 rule 5, F-2 row and still-open list, §12.1 point 6 and §14 (rows X1 and X4, open points) updated. X2, X3 and X5 not resolved; ADR-022 remains Proposed. Not approved. |
| 0.11.1 | 2026-12-15 | Wording and reference corrections from the consistency audit; no decision changed: §12.2 rule 7 distinguishes Worker Run references already represented in the approved domain model (Candidates, Completion Recommendations, Follow-up Proposals) from the Stage 2 requirement for Worker-created Commitment Versions and automatically captured Commitments, whose representation is left to Stage 7 (F9); §14 Question E technical details no longer list manual creation of recurring commitments, decided by Question F (F10); §6.4 automatic-capture provenance now cites Questions H and I instead of X2 (F11). X2 and X3 remain open. Not approved. |
| 0.12.0 | 2026-12-15 | Owner decision recorded: F5 — governing-document alignment of the T2 rule (new paragraph in §2). Stage 2 approval establishes the T2 rule as an approved design decision but does not amend REVIEW_CONTRACT §7; the §7 amendment is a separate, controlled fold-in task after Stage 2 approval, under the applicable change-control procedure (AUTHORITY_ENVELOPE §11), and must distinguish prohibited T2 from permitted N3 and N4 creation. Governing wording remains unchanged until that amendment is approved. §14 fold-in dependency updated. No authority granted; X2, X3 and the merge-status question unchanged. Not approved. |
| 0.12.1 | 2026-12-16 | Wording correction (B1); no decision changed: §2 F5 no longer names AUTHORITY_ENVELOPE §11 as the change-control procedure for the REVIEW_CONTRACT §7 amendment; the procedure is not yet established and whether §11 applies remains open under ADR-023 requirement 6. Not approved. |
| 1.0.0 | 2026-12-16 | Approved by the project owner (version 0.12.1) as the M1 Stage 2 commitment state-transition specification; owner-approval record added in §2: [D] decisions approved; [R] recommendations approved as the Stage 2 baseline, revisable only with owner approval, except those tied to an open question; [?] items unresolved; the §13 "no partial change is kept" statement is not an atomicity guarantee (Stage 8). X2 deferred to Stage 4 and Stage 7, X3 to Stage 8, F17 to Stage 7, each with interim restrictions. ADR-022 confirmed on the same date (header updated). B1 change-control question remains open (ADR-023 requirement 6). Does not amend REVIEW_CONTRACT, AUTHORITY_ENVELOPE or DOMAIN_MODEL, approve M1, authorize M2 or authorize implementation. |
