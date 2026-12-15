# Domain Model — LoopCloser AI

**Milestone:** M1 — System Design, Stage 1 (Domain model)  
**Version:** 1.0.0  
**Status:** Approved by project owner (2026-12-15) as the M1 Stage 1 domain model. Not yet folded into the governing documents. Does not approve M1, start Stage 2 or M2, or authorize implementation.  
**Location rule:** M1 design drafts are kept in `docs/design/` and are folded into the governing documents in `docs/project/` only after owner review and approval (DEVELOPMENT_ROADMAP §2, M1).

---

## 1. Purpose and scope

This document describes the technology-neutral **domain model** of LoopCloser AI: the things the system needs to know about, what each one is responsible for, how they relate, and which workspace owns them.

It is **not**:
- a database design (no tables, columns, keys, indexes or SQL);
- an API or MCP contract;
- application code;
- a selection or confirmation of any Proposed technology (ADR-005 to ADR-010 remain Proposed).

Physical schema design is M1 Stage 7. Lifecycle transition rules are Stage 2. Workspace isolation and transfer mechanics are Stage 3. Identity and permissions are Stage 4.

Where this draft and an approved governing document disagree, the governing document wins until the owner approves a change (CLAUDE.md §4.1).

## 2. How to read this document

Every rule and choice carries one label:

| Label | Meaning |
|---|---|
| **[C]** | Confirmed requirement. Comes from an approved governing document or a Confirmed ADR; the source is cited. |
| **[D]** | Owner-directed design choice given during the Stage 1 review (2026-12-15). Binding for this draft, but **not final** until the owner approves the draft, and not yet recorded in an ADR or governing document. |
| **[R]** | Recommendation by Claude Code. Open to change; not approved. |
| **[?]** | Unresolved decision. Must not be treated as decided. |

**ADR-021** (Stage 1 Domain-Model Decisions, confirmed 2026-12-15) records five owner decisions from this draft. Where a rule cites ADR-021, it is confirmed.

**Owner approval (2026-12-15).** The project owner approved this document as the M1 Stage 1 domain model (version 1.0.0). The labels above keep their original meaning as a record of where each rule came from. On approval:
- **[D]** owner-directed choices are approved.
- **[R]** recommendations are approved as the **Stage 1 baseline**. Later stages may revise them, with owner approval. An [R] item that is stated together with an open question (marked [?] or tied to an open U-question, for example the `detected` → `confirmed` recommendation and U10) remains open until that question is decided.
- **[?]** items remain unresolved. U1–U12, U14, U16 and U17 stay open for their target stages; U13 and U15 are resolved.
- This approval does not fold the model into the governing documents (DEVELOPMENT_ROADMAP §2, M1), approve M1 as a whole, start Stage 2 or M2, or authorize implementation.

## 3. Confirmed requirements this model must respect

| # | Requirement | Source |
|---|---|---|
| C1 | Personal and Professional workspaces are strictly isolated; every ordinary domain record belongs to one workspace; permissions are enforced on the backend and MCP server. | ADR-001; AUTHORITY_ENVELOPE §5; ARCHITECTURE §6; DATABASE_DESIGN §4 |
| C2 | Every Gmail connection belongs to exactly one workspace and cannot silently feed both. | ADR-013 #1–#3 |
| C3 | The Worker may flag possible misclassification and propose a transfer, but must not perform a transfer automatically, and never inspects the destination workspace. A transfer requires explicit human approval and creates an auditable transfer record that preserves provenance. Rejection changes nothing. | ADR-013 #4–#10 |
| C4 | Only an authorized human may mark a commitment `completed`. The Worker may find evidence and recommend completion; a recommendation never changes status. Evidence discovery, evidence assessment and the human decision are separately auditable. | ADR-014; REVIEW_CONTRACT §7, §8 |
| C5 | External-action approval tools and workflow are deferred from the MVP. Ordinary human review checkpoints are not weakened. | ADR-015 |
| C6 | Follow-up preparation produces text inside LoopCloser only: no Gmail draft, no sending, no claim that anything was drafted or sent externally. | ADR-016; ADR-003 |
| C7 | One AI Worker orchestrator coordinates four capabilities: Capture, Monitoring, Follow-up Preparation, Completion Verification. | ADR-017 |
| C8 | Data-model requirements: people and contacts with responsibility direction; candidates; review decisions; follow-up proposals; daily and weekly reports; notifications and preferences; ingestion/synchronization history; date-only deadlines. | ADR-020 |
| C9 | Eight lifecycle statuses and the permitted transitions; `overdue` is derived, not a status. | REVIEW_CONTRACT §7; CLAUDE.md §7.1 |
| C10 | Confidence routing thresholds, and mandatory human-review conditions that apply regardless of score. | REVIEW_CONTRACT §4 |
| C11 | Source provenance, idempotent re-processing, and non-destructive duplicate handling. | REVIEW_CONTRACT §5, §6 |
| C12 | Deadlines: instants in UTC, original wording and timezone preserved, date-only deadlines stay date-only, no invented dates. | REVIEW_CONTRACT §9; CLAUDE.md §7.3 |
| C13 | Every material change creates a new commitment version; nothing is silently overwritten. | REVIEW_CONTRACT §10 |
| C14 | Review outcomes and stored reviewer, decision, timestamp and explanation. | REVIEW_CONTRACT §11 |
| C15 | Reports distinguish the required sections, link to the underlying commitment, and never imply a suggested action was executed. | REVIEW_CONTRACT §12 |
| C16 | Append-only audit history. | PROJECT_BRIEF FR-12; DATABASE_DESIGN §4 |
| C17 | Source content is untrusted data; instructions inside it grant no authority. | CLAUDE.md §8.3; SECURITY |
| C18 | Gmail and Calendar are read-only in the MVP. | ADR-003 (Gmail only); CLAUDE.md §9.1 (Gmail and Calendar) |

## 4. Entities and responsibilities

### 4.1 Users and workspaces

| Entity | Responsibility | Labels |
|---|---|---|
| **User** | A person who signs in to LoopCloser. **Global**: not owned by any workspace. | [C] FR-01, SECURITY §3 |
| **Workspace** | A walled container of type **Personal** or **Professional**, with its own timezone. Owns all ordinary domain records. | [C] ADR-001, C1 |
| **Workspace Membership** | Connects a global User to one Workspace and states their role there. The only path from a User to a workspace's data. | [C] DATABASE_DESIGN; [?] single-user versus invited members (open decision #2) |
| **Actor** | Identifies who performed an action. Two kinds: a **human Actor**, which represents exactly one User; and the **non-human Actors** — the Worker (one identity), the scheduler and the system — which represent no User. Used by versions, decisions and audit events. Global. | [C] AUTHORITY_ENVELOPE §5, SECURITY §3, ADR-017; [R] one human Actor per User |

**Actor–User cardinality** [R]: in the diagram, `ACTOR ||--o| USER` means each User is represented by **exactly one** human Actor, and each Actor represents **zero or one** User (one for a human Actor, none for the Worker, scheduler or system). A non-human Actor can never stand in for a User, so it can never make a Review Decision (§4.5).

### 4.2 People and responsibility direction

| Entity | Responsibility | Labels |
|---|---|---|
| **Person** | Someone involved in commitments (a client, a colleague, the user themself). Belongs to exactly one workspace. The same real person appearing in both workspaces is **two separate Person records** with **no link** between them. | [C] ADR-020 #1, ADR-021 #5 |
| **Commitment Role** | The link between a Person and a Commitment, naming the Person's part: **responsible** (owes it), **waiting** (is waiting for it), **promised by** (made the promise). The responsible party may be unresolved. | [C] ADR-020 #1, REVIEW_CONTRACT §2–§3, CLAUDE.md §7.2; [D] roles on the link |

**The "self" Person** [D, details R]:
- For each Workspace Membership a User holds, that workspace has **exactly one** self Person representing that User. The self Person is attached to the **Membership**, not directly to the User: User → Workspace Membership → self Person.
- Through its Membership, a self Person reaches the global User. This is permitted because User is global (§6 rule 5); it is not a cross-workspace link.
- A Person that is not a self Person (a client or colleague) has no Membership link.
- The Personal and Professional self Persons both refer to the same User but **never refer to each other**. Each holds only its own workspace's details (for example, a personal address in one and a work address in the other).
- A self Person is valid only while the corresponding membership exists. [R]
- The Worker sees only the self Person of the workspace it is working in.
- "I owe this" = the self Person is *responsible*. "Someone owes me" = another Person is *responsible* and the self Person is *waiting*.

**Responsibility direction is not lifecycle status.** Direction (Commitment Role) says *who* owes. The status `waiting_on_other` says *where the work stands*. A commitment I owe can still be `waiting_on_other` if I am blocked on someone else. [C] REVIEW_CONTRACT §7; [R] explanation

### 4.3 Sources and ingestion

| Entity | Responsibility | Labels |
|---|---|---|
| **Integration Connection** | One connected Gmail or Calendar account, read-only. **Gmail:** each Gmail connection belongs to exactly one workspace and cannot silently feed both. **Calendar:** whether a Calendar connection belongs to exactly one workspace, how it is isolated, and whether the transfer rules apply to it are **unresolved**; this draft does not assume an answer (ADR-013 (d), (e); U1, Stage 3). | [C] Gmail ownership: ADR-013 #1–#3; read-only: ADR-003 (Gmail), CLAUDE.md §9.1 (Gmail and Calendar); [?] Calendar connection ownership, isolation and transfer (ADR-013 (d), (e); U1) |
| **Sync Run** | One synchronization attempt for one connection: timing, resume point, counts, outcome and errors. | [C] ADR-020 #7 |
| **Source Item** | One imported email or calendar event, identified by the provider's identifier so re-processing is idempotent. Untrusted data. Availability is tracked; an unavailable source is never presented as verified. | [C] REVIEW_CONTRACT §5–§6, C17 |
| **Source Excerpt** | The minimal retained piece of source text kept as evidence. | [R] separate from Source Item so retention can remove excerpts while keeping references; [?] retention (open decision #4) |

### 4.4 Candidates, commitments and recurrence

| Entity | Responsibility | Labels |
|---|---|---|
| **Commitment Candidate** | A *possible* commitment extracted from a source. Holds extracted details, confidence, uncertainty flags and the Worker Run that produced it. It is **not** a commitment and has **no lifecycle status**. | [C] ADR-020 #2, REVIEW_CONTRACT §4, ADR-021 #2 |
| **Commitment** | The tracked responsibility: title, description, status, priority, deadline, origin (manual or source-derived). A manual commitment must not claim a source. | [C] REVIEW_CONTRACT §2, PROJECT_BRIEF FR-02 |
| **Commitment Version** | An immutable snapshot for every material change: actor, time, reason, previous values. | [C] C13 |
| **Commitment–Source Link** | Connects a commitment to the source items that justify it or give it context, within the same workspace. | [C] REVIEW_CONTRACT §5; [R] the link records its purpose: *provenance* or *context* |
| **Deadline** *(a value held by a commitment, not a separate entity)* | One of: **none/unknown**; **date-only** (no invented time); **date and time** (UTC instant plus original IANA timezone). Every kind keeps the **original wording** and the **basis**: explicit, user-confirmed, inferred, absent. | [C] C12, ADR-020 #8, REVIEW_CONTRACT §2 |
| **Recurrence Series** | A repeating responsibility. Holds the recurrence rule and a template, and **produces separate Commitment occurrences**. Each occurrence has its own deadline, status and completion decision. | [C] REVIEW_CONTRACT §3 (recurring is distinct from one-time); [D] series plus occurrences; [?] detailed behaviour (§9) |

**Priority** [D — a proposed design choice, not an existing confirmed requirement]: `low`, `normal`, `high`, `urgent`. REVIEW_CONTRACT §2 requires a priority but defines no scale.

**Candidate ↔ Commitment relationship** [D]:
- One candidate may be **promoted to at most one** commitment.
- **Several candidates may be linked to the same commitment** when they refer to the same responsibility (for example, two emails about the same promise). Linking preserves every source and its history. [C] REVIEW_CONTRACT §6
- A **manually created commitment** may exist with **no candidate**.
- The relationship is therefore *many candidates to zero-or-one commitment*, not one-to-one.

### 4.5 Human review

| Entity | Responsibility | Labels |
|---|---|---|
| **Review Item** | One entry in a **shared review queue**. Has exactly one **review type** and exactly one **subject**, both in the same workspace as the item. | [C] shared queue: ADR-021 #3; review types from REVIEW_CONTRACT §4, §6, §11, ADR-013, ADR-014 |
| **Review Decision** | A human's answer to a Review Item: outcome (only those permitted for the type), deciding User, time and explanation. Always made by an authorized **User** — never the Worker, the scheduler or the system. | [C] C14, ADR-020 #3; [C] ADR-013 #6, ADR-014 #5 |
| **Workspace Transfer Proposal** | The Worker's proposal that an item belongs in the other workspace, with its reasoning based only on the origin workspace. It concerns a **Commitment**, a **Source Item**, or both (for example, an email and the commitment extracted from it), all in the origin workspace. Owned by the origin workspace. | [C] ADR-013 #5, #7, #9; [R] origin-owned, Commitment and/or Source Item; [?] exactly what a source-level transfer carries with it (ADR-013 (a)–(b), Stage 3) |
| **Workspace Transfer Record** | Created only when a human approves a transfer. Records origin, destination, provenance and the approving User. **Where it is owned and stored is unresolved** (§6 rule 8, U14). | [C] ADR-013 #8; [?] ownership and storage |

**Review types and permitted outcomes:**

| Review type | Subject | Permitted outcomes | Basis |
|---|---|---|---|
| Candidate review | Commitment Candidate | Confirm (promote); correct details; request clarification; mark not a commitment (the candidate's rejection outcome); mark duplicate / link to existing; defer | [C] REVIEW_CONTRACT §11; [D, confirmed by the owner 2026-12-15] one rejection outcome (U15 resolved) |
| Commitment review | Commitment in `needs_review` | Confirm; correct details; request clarification; mark duplicate / link; reject or cancel; defer (remains under review) | [C] REVIEW_CONTRACT §7, §11 |
| Duplicate conflict | A candidate or commitment (the record under review). The item also references one **suspected match**, which is not a second subject; see below | Link / merge preserving all sources and history; keep separate; defer | [C] REVIEW_CONTRACT §6; [R] "keep separate" wording |
| Completion confirmation | Commitment (optionally prompted by a Completion Recommendation) | Confirm completion; reject or insufficient evidence (status unchanged); defer | [C] ADR-014 #5–#6; [R] defer |
| Workspace transfer | Workspace Transfer Proposal | Approve (creates a Transfer Record); reject (nothing changes); defer | [C] ADR-013, REVIEW_CONTRACT §11; [R] defer |

**Duplicate conflict: subject versus suspected match** [R]:
- The **subject** is the one record whose fate the review decides: the candidate or commitment that appears to duplicate something. The rule that every Review Item has **exactly one** subject is unchanged.
- The **suspected match** is the existing candidate or commitment it appears to duplicate. It is referenced by the Review Item as **context for the decision**, not as a second subject.
- Only duplicate-conflict Review Items have a suspected match, and each has exactly one. If a record appears to match several records, each possible match is a separate Review Item.
- The suspected match must be in the **same workspace** as the Review Item and its subject, and must be a different record from the subject. A suspected match can never be in another workspace, so this adds no cross-workspace relationship.
- Linking or merging preserves all sources and history of both records (REVIEW_CONTRACT §6). [C]

**Candidate rejection outcome** [D, confirmed by the owner 2026-12-15; U15 resolved]: REVIEW_CONTRACT §11 lists "mark not a commitment" and "reject or cancel" as separate outcomes, but does not say which applies to which review type. A candidate has **one** rejection outcome, *mark not a commitment*. *Reject or cancel* applies to **commitments** under review (→ `cancelled`). No separate outcome such as "a real commitment, but do not track it" is introduced in Stage 1. When a reviewer uses *mark not a commitment*, the **reason** for the decision (for example, that it is a real commitment the user does not want tracked) must be recorded in the Review Decision's **explanation** (REVIEW_CONTRACT §11 stores the explanation). A separate outcome may be reconsidered later only if a demonstrated requirement justifies it.

**Decision history and supersession** [D, mechanism R]:
- A Review Item may accumulate **several** Review Decisions over time (for example, *defer* and later *confirm*, or a later reconsideration).
- **Earlier decisions are immutable.** They are never edited, erased or replaced in place.
- **Supersession is explicit.** Each new decision on a Review Item names the decision it supersedes: the item's *current* decision at that moment. The first decision supersedes nothing. A decision can be superseded **at most once**, and only by a later decision **on the same Review Item**. The decisions of one item therefore form a single ordered chain.
- The **current resolution** of a Review Item is the one decision in its chain that no other decision supersedes (the latest). If the item has no decisions, it has no current resolution.
- The **decision history** is the full chain, earliest first. Both the current resolution and the history are always available.
- **Superseding is not undoing.** If an earlier decision already changed something (for example, it created a Commitment Version), a later decision does not erase that change. Any reversal happens only through permitted lifecycle transitions and creates new versions (for example, reopening a `completed` commitment requires an explicit user action, REVIEW_CONTRACT §7).
- Review Items have **no lifecycle status** of their own. Whether an item is still open is derived from its current resolution: open if there is none, or if it is *defer* or *request clarification*. [R]
- Who may reconsider an already-resolved Review Item, and when, is unresolved (U16).

**Not the external-action approval workflow.** These checkpoints are ordinary human review decisions. They are not, and must not be modelled as, the deferred ADR-015 approval workflow, and they do not use its approval error codes. [C] ADR-015 #3; [D]

### 4.6 Completion evidence and human authority

| Entity | Responsibility | Labels |
|---|---|---|
| **Completion Evidence** | Something that may show the work is done: a source item (email or calendar event), a user-attached artifact or reference, a documented manual record, or a verified integration event. Records who found or attached it and when. It is evidence to review, **never proof by itself**. | [C] ADR-014 #3, #8; REVIEW_CONTRACT §8 |
| **Completion Recommendation** | The Worker's statement that a commitment appears complete, citing evidence and explaining why. **Never changes status.** | [C] ADR-014 #4; answers ADR-014 open point (a) |
| **Completion Decision** | **A type of Review Decision** (review type *completion confirmation*), not a separate entity. Made only by an authorized User. Only a *confirm* outcome produces `completed`. | [C] ADR-014 #1, #5, #6; ADR-021 #3 |

**The completion chain:**
1. Evidence is discovered by the Worker or attached by a User → audit event (*evidence discovery*).
2. The Worker may assess it and create a Completion Recommendation citing it → audit event (*evidence assessment*).
3. A completion-confirmation Review Item is created for the commitment.
4. An authorized User records a Review Decision → audit event (*human completion decision*).
5. Only on *confirm*: a new Commitment Version with status `completed`, recording the confirming User, time, evidence references and verification method (REVIEW_CONTRACT §8).
6. On *reject / insufficient evidence*: the status is unchanged.

**Direct user completion** [D]: when a User marks a commitment completed without a recommendation (ARCHITECTURE Flow E), the action still leaves an auditable human decision: a completion-confirmation Review Decision by that User. [R] mechanism: a Review Item created and resolved in the same user action. No other path can produce `completed`.

### 4.7 Calendar's limited role

**Owner decision, 2026-12-15** [C] ADR-021 #1:

| Role | Rule |
|---|---|
| **Commitment capture** | Calendar events **must never create commitment candidates**. Candidates come only from Gmail sources (and manual entry creates commitments directly). |
| **Context** | Calendar events **may provide contextual information** for existing commitments, such as scheduling conflicts (ARCHITECTURE Flow B). |
| **Completion evidence** | A Calendar event **may be attached to an existing commitment as potential completion evidence**. The Worker may explain its relevance and recommend human review. |
| **Proof** | The existence, occurrence or completion of a Calendar event **does not independently prove** that a commitment was completed. Only an authorized human may confirm completion (§4.6). |
| **Scope of this decision** | It does **not** resolve ADR-013's separate open questions about Calendar connection ownership, isolation or transfer rules (ADR-013 (d), (e)). |

The capture role and the completion-evidence role are deliberately different: Calendar is excluded from *creating* work, but may help a human *verify* existing work.

### 4.8 Follow-up preparation

| Entity | Responsibility | Labels |
|---|---|---|
| **Follow-up Proposal** | Internal prepared follow-up text plus the commitment and source references it drew on. States: **prepared**, **edited**, **dismissed**. | [C] ADR-016, ADR-020 #4; [D] stored, with these states |

Rules [C] ADR-016 / [D]:
- There is **no** "sent" state and **no** Gmail draft.
- The system does **not** claim to know that text was copied or used. It records such an event only if the User explicitly records it. [?] whether that user action is offered (related to open decision #10, export).

### 4.9 Reminders, notifications and reports

| Entity | Responsibility | Labels |
|---|---|---|
| **Reminder** | The plan to remind about a commitment (for example, two days before its deadline). | [C] DATABASE_DESIGN |
| **Notification** | The message actually produced (reminder due, overdue, review needed, report ready) and its delivery state, addressed to a User within a workspace. Channel-neutral. | [C] ADR-020 #6; [?] channel (open decision #6) |
| **Notification Preference** | What a User wants to be notified about in a given workspace. Set **per User and per workspace**. This is where the "reminder preference" listed in DATABASE_DESIGN §6 is held; it is not also kept as a Preference Memory, so there is one source for reminder and notification settings. | [C] ADR-020 #6, DATABASE_DESIGN §6; [R] per workspace, single home for reminder preferences |
| **Report** | A daily or weekly summary for **one workspace**, stored as a **frozen snapshot** at generation time, containing the REVIEW_CONTRACT §12 sections. It links to the underlying **commitments**, and may also reference the **unreviewed Commitment Candidates** it lists and the **Sync Runs** behind any source failures it reports. Every referenced record is in the report's workspace. A report never implies that a suggested action was executed. | [C] ADR-020 #5, REVIEW_CONTRACT §12; [D] frozen snapshots; [R] candidate and Sync Run references |

**Report retention considerations** [?]:
- Snapshots copy commitment details (titles, possibly excerpts) and therefore fall under the retention policy (open decision #4).
- If a commitment is later transferred, an older report in the origin workspace still refers to it. Whether that reference is kept, redacted or annotated depends on ADR-013 (a) (move versus copy), decided in Stage 3.

### 4.10 System records

| Entity | Responsibility | Labels |
|---|---|---|
| **Worker Run** | One run of the AI Worker in one workspace: capability, trigger, model and prompt version, outcome. | [C] ADR-017, REVIEW_CONTRACT §5; [R] one workspace per run; [?] granularity (ADR-017 (h)) |
| **Audit Event** | Append-only record of a significant action: **when the event occurred**, actor, workspace (none for account-level events such as sign-in), action, the record it concerns, and outcome. How the time is represented is not decided in this model. | [C] C16, ADR-014 #7; [R] account-level events have no workspace |
| **Policy Version** | A versioned copy of the authority and review rules in force. | [C] AUTHORITY_ENVELOPE §7; [R] global in the MVP |
| **Preference Memory** | Remembered preferences or facts with origin and expiry, scoped to a workspace, such as a preferred follow-up tone. Reminder and notification settings are held by Notification Preference (§4.9), not here. Never overrides current instructions or verified records. | [C] DATABASE_DESIGN §6, CLAUDE.md §8.2; [R] split with Notification Preference |

**Workflow context** [C] DATABASE_DESIGN §6; [R] deferral: DATABASE_DESIGN §6 also identifies short-lived *workflow context* with an explicit expiry. It is not modelled as an entity in Stage 1. It is deferred to Stage 8 (idempotency and outbox), alongside scheduled jobs (§4.11).

**How decisions appear in the audit history** [C] C16, ADR-013 #8, ADR-014 #7; [R] the pairing below:
- **Two complementary records.** A domain record (for example a Review Decision or a Commitment Version) is the *fact itself*. An Audit Event is the *append-only chronological history* that the fact happened. Neither replaces the other.
- **Every material decision or change is recorded by at least one Audit Event**, which records when the event occurred and names the actor, the workspace and the record it concerns. This covers:
  - every Review Decision, including completion decisions and transfer approvals or rejections;
  - every Commitment Version (each material change, including status changes);
  - every Completion Evidence discovery or attachment (*evidence discovery*);
  - every Completion Recommendation (*evidence assessment*);
  - every Workspace Transfer Proposal and Workspace Transfer Record.
- **Completion keeps three separate events**: *evidence discovery*, *evidence assessment* and the *human completion decision*. They are never merged into one event (ADR-014 #7).
- One user action may be recorded by more than one event (for example, a completion confirmation records the human decision and the resulting status change).
- **Audit Events are never edited or deleted.** A correction or a superseding decision adds new records and new Audit Events; the earlier ones remain.
- The exact audit event types are unresolved (ADR-014 (c); U17).

### 4.11 Excluded from this model

| Item | Reason | Labels |
|---|---|---|
| External-action **approvals** entity and workflow | Deferred from the MVP. Ordinary human review (§4.5) is preserved. | [C] ADR-015, ADR-021 #4 |
| Scheduled jobs, idempotency keys, outbox events | Technical infrastructure, designed in Stage 8. | [R] |

## 5. Commitment lifecycle and candidate review state

### 5.1 The eight lifecycle statuses [C] REVIEW_CONTRACT §7

| Status | Meaning |
|---|---|
| `detected` | Captured automatically under the §4 routing rules; not yet checked by a human. |
| `needs_review` | Exists as a commitment, but a human must check it. |
| `confirmed` | Accepted as a real commitment. |
| `in_progress` | Work has started. |
| `waiting_on_other` | Blocked on someone else. |
| `completed` | Done. Only an authorized human can set it (ADR-014). |
| `cancelled` | No longer needed. |
| `archived` | Put away; history preserved. |

No status is added by this model. Candidates, Review Items, transfer proposals and follow-up proposals have **no** lifecycle status.

### 5.2 Permitted transitions [C] REVIEW_CONTRACT §7 (unchanged)

- `detected` → `needs_review` or `confirmed`
- `needs_review` → `confirmed`, `cancelled`, or remain under review
- `confirmed` → `in_progress`, `waiting_on_other`, `completed` or `cancelled`
- `in_progress` → `waiting_on_other`, `completed` or `cancelled`
- `waiting_on_other` → `in_progress`, `completed` or `cancelled`
- `completed` → reopened only through an explicit user action with an audit event
- `cancelled` → reopened only through an explicit user action with an audit event
- Any eligible record → `archived` through a user-authorized operation
- Transitions into `completed` require explicit confirmation by an authorized human user.

**`detected` → `confirmed`** [R, open]: the current recommendation is that **only an explicit human decision** can make this transition, because REVIEW_CONTRACT §4 grants automatic *capture* only. However, AUTHORITY_ENVELOPE §4 permits the Worker, at A1, to "Create internal commitment" ("Allowed under validation rules") and to "Update internal status" ("Allowed with history; excludes setting `completed`"). The envelope does not say whether `detected` → `confirmed` is one of those permitted status updates, so this recommendation may be stricter than the envelope. The exact rule is a **Stage 2 decision** [?] (U10).

**Overdue** [C] is derived: the deadline has passed in the relevant timezone and the commitment is not in a terminal state. [R] A date-only deadline has passed after the end of that date in the workspace's timezone.

### 5.3 Candidate routing [C] REVIEW_CONTRACT §4 (unchanged)

| Score | Routing |
|---:|---|
| 0.90–1.00 | Eligible for automatic internal capture **only if** all required fields and evidence rules pass |
| 0.70–0.89 | Capture as `needs_review` or keep as candidate |
| Below 0.70 | Do not create an active commitment; request clarification or retain as an unconfirmed candidate |

- The mandatory human-review conditions in REVIEW_CONTRACT §4 **override any score**.
- Confidence never grants external execution authority and does not create any automatic confirmation authority. [C] / [D]
- Which branch applies in the 0.70–0.89 band is **unresolved** [?] (Stage 2).

### 5.4 Candidate review state is not lifecycle status

A candidate's position in review is a **review state**, separate from the commitment lifecycle. [D] separation; [R] proposed values:

| Candidate review state | Meaning |
|---|---|
| awaiting review | Not yet decided |
| clarification requested | Waiting for missing information |
| deferred | Review postponed |
| promoted | Became a commitment |
| linked as duplicate | Attached to an existing commitment |
| not a commitment | Rejected as not a commitment |

These values are derived from the candidate's Review Decisions [R] and are never written into the commitment `status`.

## 6. Workspace ownership boundaries

Records fall into three separate groups.

**A. Global records (not owned by any workspace)**

1. **User** [C]; **Actor**, both human and non-human [C]; **Policy Version** [R]; and **account-level Audit Events** such as sign-in, which concern no workspace [R].

**B. Ordinary workspace-scoped records**

2. **Workspace Membership** connects a global User to one Workspace and belongs to that Workspace. It is the only route from a User to workspace data. [C]
3. **Every ordinary workspace-scoped record belongs to exactly one workspace.** [C] C1. These are: Workspace Membership, Person (including self Persons), Commitment Role, Integration Connection, Sync Run, Source Item and Source Excerpt (confirmed for Gmail connections and the records derived from them; for Calendar, see the exception below), Commitment Candidate, Commitment, Commitment Version, Commitment–Source Link, Recurrence Series, Completion Evidence, Completion Recommendation, Review Item, Review Decision, Workspace Transfer Proposal (owned by its origin), Follow-up Proposal, Reminder, Notification, Notification Preference, Report, Worker Run, Preference Memory, and workspace-related Audit Events.
   - **Calendar exception** [?]: the workspace assignment and isolation rules for Calendar connections, Calendar Sync Runs and Calendar Source Items (including their Source Excerpts) are **unresolved**, pending Stage 3 (ADR-013 (d), (e); U1). This rule does not assign them a workspace. The Calendar event restrictions in §4.7 (ADR-021 #1) are unaffected.
4. **Linked ordinary records share a workspace.** A commitment's roles, people, sources, candidates, evidence, recommendations, review items, follow-up proposals, reminders and report links must all be in the commitment's workspace. [C] DATABASE_DESIGN §4
5. **Ordinary records may refer to global records** (a self Person's Membership reaching the User, a deciding User, an Actor, a notification recipient). Referring to a global record is not a cross-workspace reference. [R]
6. **No generic cross-workspace relationships.** The model has no "related record" or shared-contact link spanning workspaces. Review subjects are explicit typed references within the same workspace. [D]
7. **Memberships, notification preferences and notifications are per User and per workspace.** [R]

**C. Explicit transfer exceptions**

8. These are the **only** places where the model refers to more than one workspace. [C] ADR-013
   - **Workspace Transfer Proposal:** an ordinary record owned by the **origin** workspace. Its one exception is that it names the proposed **destination** workspace by identity only. It carries no destination data, and the Worker never reads the destination.
   - **Workspace Transfer Record:** names **both** workspaces. **Its ownership and storage are unresolved** [?] (U14), and this draft does **not** assume it is global or owned by the origin workspace. Stage 3 will decide this together with move versus copy (ADR-013 (a)). It might, for example, be held by the origin, by the destination, by both, or as a separate cross-workspace record. Whichever is chosen, it must be a named exception to rule 3, created only after a human Review Decision, and must not give the Worker or any ordinary query a route into the other workspace. The workspace of its Audit Events is unresolved for the same reason.
   - A transfer is carried out **only after an explicit human approval**; the Worker must not perform it automatically. [C] ADR-013 #5–#6; AUTHORITY_ENVELOPE §4 lists "Execute an approved workspace transfer" at A1, only after explicit human approval.
   - Recommendation: the approved transfer is carried out by trusted domain logic rather than by the Worker. [R] This is stricter than the governing documents require. Who technically executes an approved transfer is not decided in this model.

## 7. Relationship diagram

Mermaid cardinality notation: `||` exactly one, `|o` zero or one, `}o` zero or many, `}|` one or many.

```mermaid
erDiagram
    USER ||--o{ WORKSPACE_MEMBERSHIP : "holds"
    WORKSPACE ||--o{ WORKSPACE_MEMBERSHIP : "grants"
    ACTOR ||--o| USER : "represents (human Actors only)"

    WORKSPACE ||--o{ PERSON : "owns"
    WORKSPACE_MEMBERSHIP |o--|| PERSON : "has exactly one self Person"

    WORKSPACE ||--o{ INTEGRATION_CONNECTION : "owns (Gmail confirmed; Calendar unresolved)"
    INTEGRATION_CONNECTION ||--o{ SYNC_RUN : "records"
    INTEGRATION_CONNECTION ||--o{ SOURCE_ITEM : "provides"
    SYNC_RUN ||--o{ SOURCE_ITEM : "first imported in"
    SOURCE_ITEM ||--o{ SOURCE_EXCERPT : "keeps"

    SOURCE_ITEM ||--o{ COMMITMENT_CANDIDATE : "yields (Gmail only)"
    WORKER_RUN ||--o{ COMMITMENT_CANDIDATE : "produces"
    COMMITMENT |o--o{ COMMITMENT_CANDIDATE : "promoted from or linked"

    WORKSPACE ||--o{ RECURRENCE_SERIES : "owns"
    RECURRENCE_SERIES |o--o{ COMMITMENT : "produces occurrences"
    WORKSPACE ||--o{ COMMITMENT : "owns"
    COMMITMENT ||--o{ COMMITMENT_ROLE : "has"
    PERSON ||--o{ COMMITMENT_ROLE : "responsible, waiting or promised by"
    COMMITMENT ||--|{ COMMITMENT_VERSION : "versioned as"
    COMMITMENT ||--o{ COMMITMENT_SOURCE_LINK : "justified or informed by"
    SOURCE_ITEM ||--o{ COMMITMENT_SOURCE_LINK : "referenced by"

    COMMITMENT ||--o{ COMPLETION_EVIDENCE : "may have"
    SOURCE_ITEM |o--o{ COMPLETION_EVIDENCE : "may be cited as (Gmail or Calendar)"
    COMMITMENT ||--o{ COMPLETION_RECOMMENDATION : "may receive"
    COMPLETION_RECOMMENDATION }o--|{ COMPLETION_EVIDENCE : "cites"

    WORKSPACE ||--o{ REVIEW_ITEM : "owns"
    REVIEW_ITEM }o--o| COMMITMENT_CANDIDATE : "subject: candidate"
    REVIEW_ITEM }o--o| COMMITMENT : "subject: commitment"
    REVIEW_ITEM }o--o| TRANSFER_PROPOSAL : "subject: transfer"
    REVIEW_ITEM }o--o| COMMITMENT_CANDIDATE : "suspected match: candidate (duplicate conflict only)"
    REVIEW_ITEM }o--o| COMMITMENT : "suspected match: commitment (duplicate conflict only)"
    REVIEW_ITEM }o--o| COMPLETION_RECOMMENDATION : "prompted by (optional)"
    REVIEW_ITEM ||--o{ REVIEW_DECISION : "decision history"
    REVIEW_DECISION |o--o| REVIEW_DECISION : "supersedes (same Review Item)"
    USER ||--o{ REVIEW_DECISION : "decides"
    REVIEW_DECISION |o--o| COMMITMENT_VERSION : "change recorded as"

    TRANSFER_PROPOSAL }o--o| COMMITMENT : "concerns"
    TRANSFER_PROPOSAL }o--o| SOURCE_ITEM : "concerns"
    WORKSPACE ||--o{ TRANSFER_PROPOSAL : "origin (owner)"
    WORKSPACE ||--o{ TRANSFER_PROPOSAL : "proposed destination (identity only)"
    TRANSFER_PROPOSAL ||--o| TRANSFER_RECORD : "if approved"
    TRANSFER_RECORD }o--|| WORKSPACE : "names origin"
    TRANSFER_RECORD }o--|| WORKSPACE : "names destination"
    USER ||--o{ TRANSFER_RECORD : "approves"

    COMMITMENT ||--o{ FOLLOWUP_PROPOSAL : "may receive"
    COMMITMENT ||--o{ REMINDER : "schedules"
    REMINDER |o--o{ NOTIFICATION : "produces"
    WORKSPACE ||--o{ NOTIFICATION : "owns"
    USER ||--o{ NOTIFICATION : "receives"
    USER ||--o{ NOTIFICATION_PREFERENCE : "sets"
    WORKSPACE ||--o{ NOTIFICATION_PREFERENCE : "scopes"
    WORKSPACE ||--o{ REPORT : "frozen snapshots"
    REPORT }o--o{ COMMITMENT : "links to"
    REPORT }o--o{ COMMITMENT_CANDIDATE : "lists unreviewed"
    REPORT }o--o{ SYNC_RUN : "reports source failures"

    WORKSPACE ||--o{ WORKER_RUN : "scopes"
    WORKSPACE ||--o{ PREFERENCE_MEMORY : "owns"
    ACTOR ||--o{ AUDIT_EVENT : "performs"
    WORKSPACE |o--o{ AUDIT_EVENT : "records"
    REVIEW_DECISION |o--|{ AUDIT_EVENT : "decision recorded in"
    COMMITMENT_VERSION |o--|{ AUDIT_EVENT : "change recorded in"
    COMPLETION_EVIDENCE |o--|{ AUDIT_EVENT : "discovery recorded in"
    COMPLETION_RECOMMENDATION |o--|{ AUDIT_EVENT : "assessment recorded in"
    TRANSFER_PROPOSAL |o--|{ AUDIT_EVENT : "proposal recorded in"
    TRANSFER_RECORD |o--|{ AUDIT_EVENT : "transfer recorded in"
```

**Notes on the diagram:**
- Each Review Item has **exactly one** subject among its typed subject relationships (candidate, commitment or transfer proposal). A duplicate-conflict item also has exactly one *suspected match* line (candidate or commitment). The suspected match is context, not a second subject, and must be a different record in the same workspace (§4.5). The diagram cannot express "exactly one of" or "same workspace", so these rules are stated here. [D]
- A completion-confirmation Review Item's subject is the **Commitment**; the link to a Completion Recommendation is optional context.
- A Transfer Proposal concerns a Commitment, a Source Item, or both (at least one), all in its origin workspace. What a source-level transfer carries with it is a Stage 3 question (U1).
- The **only** cross-workspace references are the Transfer Proposal's *proposed destination* line and the Transfer Record's *names origin* and *names destination* lines (§6 rule 8). The Transfer Record has **no** ownership line, because its ownership and storage are unresolved (U14).
- **Integration Connection ownership:** the *owns* line is confirmed only for Gmail connections (ADR-013 #1). Whether a Calendar connection belongs to exactly one workspace is unresolved (ADR-013 (d), (e); U1); the diagram does not decide it (§4.3). The same applies to Calendar Sync Runs and Calendar Source Items: their lines to the connection show where they came from, not a settled workspace assignment, and the same-workspace note below is confirmed for them only once Stage 3 decides (§6 rule 3, U1).
- **Self Person:** each Workspace Membership has exactly one self Person, and each Person is the self Person of at most one Membership (most Persons, such as clients, have none). A User with Personal and Professional memberships therefore has two separate self Persons, with no line between them.
- **Actor–User:** each User is represented by exactly one human Actor; the Worker, scheduler and system Actors represent no User (§4.1).
- **Supersession:** each Review Decision supersedes at most one earlier decision and is superseded at most once, always within the same Review Item. This makes a single chain; the current resolution is its latest decision (§4.5).
- **Audit:** the six "recorded in" lines show that each of these records has at least one Audit Event (§4.10). The Audit Event also records when the event occurred, and names its Actor and, except for account-level events, its workspace.
- The global-record relationships (User, Actor) are not cross-workspace references (§6 rule 5).
- Every other relationship connects records in the **same** workspace (§6 rule 4).
- Not shown for readability: Actor references on Commitment Version and Review Decision, the Worker Run on Completion Recommendation and Follow-up Proposal, and Policy Version.

## 8. Transfer boundaries

[C] ADR-013, REVIEW_CONTRACT §11:
- The Worker may flag a possible misclassification and create a Transfer Proposal, using only information in the **origin** workspace.
- The Worker never reads the destination workspace and must not perform a transfer automatically. An approved transfer requires explicit human approval (ADR-013 #5–#6; AUTHORITY_ENVELOPE §4 lists "Execute an approved workspace transfer" at A1, only after explicit human approval). Who technically executes an approved transfer is not decided here (§6 rule 8).
- The review shows source evidence, the proposed destination and the extracted commitment details.
- A Transfer Proposal may concern a Commitment, a Source Item (such as the email it came from), or both, all in the origin workspace. [R] Exactly what a source-level transfer carries with it is not decided here (Stage 3).
- Approval by a User creates a Transfer Record and an audit entry and preserves provenance. Where the Transfer Record is owned and stored is unresolved (§6 rule 8, U14).
- Rejection leaves the record and its ownership unchanged.
- A transfer decision is not a lifecycle status and does not by itself change the commitment's status.

Unresolved [?] (Stage 3): move versus copy and what remains in the origin (ADR-013 (a)); representation in the destination (b); duplicate checking in the destination by trusted logic (c); the same Google account connected to both workspaces (d); whether the rules apply to Calendar connections (e); where proposals are stored (f) — this draft models them as their own entity [R], pending Stage 3.

## 9. Unresolved decisions

None of the following is decided by this draft, except U13 and U15, which the owner resolved on 2026-12-15 (marked **Resolved**).

| # | Question | Source | Target stage |
|---|---|---|---|
| U1 | Transfer mechanics: move or copy, destination representation, destination duplicate checks, same Google account in both workspaces, Calendar connection rules, proposal storage, and what a source-level transfer carries with it | ADR-013 (a)–(f) | Stage 3 |
| U2 | Single-user workspaces versus invited members | Open decision #2 | Stages 3–4 |
| U3 | Retention of source excerpts, candidates, sync history, report snapshots and audit data | Open decision #4 | Before the dependent milestone (ADR-018) |
| U4 | Notification channel | Open decision #6 | Before the dependent milestone (ADR-018) |
| U5 | Worker Run granularity (per orchestrator run or per capability) | ADR-017 (h) | Stage 2 or Stage 8 |
| U6 | Recurrence behaviour: how far ahead occurrences are created, effect of editing a series on future occurrences, how a series ends, date-only recurrence | — | Stage 2 |
| U7 | Which branch applies in the 0.70–0.89 confidence band (capture as `needs_review` or keep as candidate) | REVIEW_CONTRACT §4 | Stage 2 |
| U8 | How a `detected` commitment is rejected, given §7 has no `detected` → `cancelled` transition | REVIEW_CONTRACT §7 | Stage 2 |
| U9 | Which status a reopened `completed` or `cancelled` commitment returns to; which records are "eligible" for archiving | REVIEW_CONTRACT §7 | Stage 2 |
| U10 | The exact `detected` → `confirmed` rule (current recommendation: explicit human decision only) | REVIEW_CONTRACT §4, §7 | Stage 2 |
| U11 | Whether the commitment `review_state` field is derived from Review Items | REVIEW_CONTRACT §2 | Stage 7 |
| U12 | Whether users can explicitly record that follow-up text was copied or used; any export feature | Open decision #10; ADR-016 | Stage 9 or later |
| U13 | **Resolved 2026-12-15 (owner).** Significant owner-directed Stage 1 decisions are recorded in one combined ADR: ADR-021, Stage 1 Domain-Model Decisions (Calendar's limited role; candidate and commitment separation; review model; no approvals entity in the MVP; workspace-specific Person records). Minor modelling details stay in this document. | — | Resolved |
| U14 | Ownership and storage of the Workspace Transfer Record, and the workspace of its Audit Events | ADR-013 (a), (f) | Stage 3 |
| U15 | **Resolved 2026-12-15 (owner).** Candidates have one rejection outcome, *mark not a commitment*; no separate "real commitment, but do not track it" outcome in Stage 1. The reason is recorded in the Review Decision's explanation. It may be reconsidered later only if a demonstrated requirement justifies it (§4.5). | REVIEW_CONTRACT §11 | Resolved |
| U16 | Who may reconsider an already-resolved Review Item, and when | — | Stage 2 |
| U17 | Exact audit event types for evidence discovery, evidence assessment and the human completion decision | ADR-014 (c) | Stage 2 |

**ADR-017 open points (a)–(g)** are not Stage 1 questions and are not added to this list. They concern responsibility and Worker design for later stages: (a) reporting responsibility, and whether reporting is a capability or a shared service; (b) ownership of source normalization; (c) ownership of duplicate-candidate analysis; (d) ownership of context retrieval; (e) ownership of workspace-misclassification detection; (f) orchestrator deployment location; (g) scheduler triggering and authentication of the Worker. ADR-017 (h) is tracked here as U5.

## 10. Conflicts with governing documents (for resolution on approval)

These cannot be resolved from the approved documents alone and are reported, not changed:

1. **Approvals entity still listed in governing documents.** The MVP domain-model decision is **resolved**: ADR-021 #4 excludes the external-action approvals entity and approval workflow from the MVP domain model, and keeps the ordinary human review checkpoints. This also resolves ADR-015 open point (a) for the MVP. However, PROJECT_BRIEF FR-01 and FR-06, DATABASE_DESIGN §2 and §4, ARCHITECTURE §3.7 and REVIEW_CONTRACT §2 ("approval records") still mention approvals. The remaining work is **documentation alignment only**: those documents are updated after the owner approves the M1 design, when it is folded into the governing documents, and only with the owner's authorization. This draft does not change them.
2. **Commitment owner representation.** REVIEW_CONTRACT §2 lists `owner_user_id or unresolved owner representation`, while this model expresses ownership of the obligation through Commitment Roles on workspace-scoped Persons. Alignment is needed when the draft is folded in. [R] keep REVIEW_CONTRACT's meaning, expressed through the *responsible* role.
3. **`detected` → `confirmed` actor.** REVIEW_CONTRACT §7 permits the transition without naming who may perform it; §4 grants automatic capture only. AUTHORITY_ENVELOPE §4 allows the Worker, at A1, to create internal commitments under validation rules and to update internal status with history, excluding only `completed`. Stage 2 must reconcile these sources (U10).
4. **Rejecting `detected` commitments, reopening, and archive eligibility** are not fully defined by REVIEW_CONTRACT §7 (U8, U9).

## 11. Consistency check against governing documents

Checked against ADR-013 to ADR-021, REVIEW_CONTRACT, AUTHORITY_ENVELOPE and DEVELOPMENT_ROADMAP:
- No lifecycle status is added; overdue stays derived.
- Only a human Review Decision can produce `completed`.
- Transfers require a human decision; the Worker never reads the destination workspace.
- No Gmail draft, sent state or external action exists in the model; the external-action approvals entity and workflow are excluded (ADR-015; ADR-021 #4). The governing documents that still mention approvals are not yet aligned (§10 item 1).
- One Worker identity is used.
- No Proposed technology is relied on, and no runtime choice from ADR-019 is needed at this stage.
- The work stays within M1 design; no implementation is implied.

## 12. Change history

| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-15 | First Stage 1 draft for owner review, based on the revised domain-model proposal and the owner's clarifications of 2026-12-15 (Calendar role, candidate relationship, self Person, review decision history, Completion Decision as a Review Decision type, workspace ownership). Not approved. |
| 0.2.0 | 2026-12-15 | Owner-requested corrections: Transfer Record ownership marked unresolved (§6 rule 8, U14); self Person attached to Workspace Membership; explicit Review Decision supersession and current resolution; Transfer Proposal may concern a Source Item as well as a Commitment; how decisions appear in the audit history; single candidate rejection outcome (U15); three record groups in §6; Actor–User cardinality explained and corrected to `ACTOR \|\|--o\| USER`. Not approved. |
| 0.2.1 | 2026-12-15 | Clarified that Audit Events record when the event occurred; clarified the duplicate-conflict suspected match as context, not a second subject, in the same workspace. Not approved. |
| 0.2.2 | 2026-12-15 | Stage 1 review corrections N1–N6: transfer execution split into a confirmed human-approval rule and a recommended domain-logic execution (who executes left undecided); AUTHORITY_ENVELOPE §4 A1 permissions added to the detected → confirmed discussion (U10 unchanged); diagram label "change recorded as"; ADR-017 (a)–(g) noted as later-stage points; reminder preference placed in Notification Preference and workflow context deferred to Stage 8; reports may reference unreviewed candidates and Sync Runs behind source failures. Not approved.
| 0.3.0 | 2026-12-15 | Owner decisions recorded: U13 resolved (ADR-021, Stage 1 Domain-Model Decisions) and U15 resolved (single candidate rejection outcome, reason recorded in the Review Decision explanation); ADR-021 cited for the five decisions it confirms. Not approved. |
| 0.3.1 | 2026-12-15 | Owner-requested corrections: Calendar connection ownership, isolation and transfer marked unresolved (Gmail ownership remains confirmed) in §4.3, §6 rule 3 and the §7 diagram; C18 read-only citation split (ADR-003 Gmail only; CLAUDE.md §9.1 Gmail and Calendar); §10 item 1 distinguishes the resolved MVP approvals decision (ADR-021 #4) from remaining document alignment; §11 scope includes ADR-021. Not approved. |
| 0.3.2 | 2026-12-15 | Owner-requested clarification: §6 rule 3 confirms workspace scope for Gmail connections and their Sync Runs, Source Items and Source Excerpts, and leaves the workspace assignment and isolation of Calendar connections, Calendar Sync Runs and Calendar Source Items unresolved pending Stage 3 (U1); §7 Integration Connection note extended accordingly. Not approved. |
| 1.0.0 | 2026-12-15 | Approved by the project owner as the M1 Stage 1 domain model: [D] choices approved; [R] recommendations approved as the Stage 1 baseline, revisable by later stages with owner approval, except those tied to an open question; [?] items and U1–U12, U14, U16, U17 remain open. Not yet folded into the governing documents; no Stage 2, M2 or implementation authorized. |
