# Review Contract — LoopCloser AI

**Document ID:** LCA-DOC-003  
**Version:** 1.2.0  
**Status:** Proposed for owner review

## 1. Purpose

The Review Contract defines how LoopCloser interprets source material, represents uncertainty, requests human review, changes commitment state and verifies completion.

## 2. Commitment record requirements

A commitment record should include:

- `commitment_id`
- `workspace_id`
- `title`
- `description`
- `owner_user_id` or unresolved owner representation
- `source_type`
- `source_reference`
- `source_timestamp`
- `deadline_at_utc` (nullable)
- `deadline_timezone` (nullable)
- `deadline_original_text` (nullable)
- `deadline_basis` (explicit, user-confirmed, inferred, absent)
- `priority`
- `status`
- `extraction_confidence`
- `review_state`
- `created_at`
- `updated_at`
- `current_version`
- `created_by` and `last_modified_by`

Related source, evidence, approval and version records are stored separately.

## 3. Extraction rules

The Worker must distinguish:
- A commitment from an informational statement.
- A request from an accepted promise.
- A user's own responsibility from another person's responsibility.
- An explicit date from an inferred date.
- A deadline from a meeting time or message timestamp.
- A recurring responsibility from a one-time commitment.
- A proposed action from a completed action.

The model must not invent an owner, deadline, recipient, completion or source.

## 4. Confidence and routing

Initial heuristic routing thresholds:

| Score | Routing |
|---:|---|
| 0.90–1.00 | Eligible for automatic internal capture if all required fields and evidence rules pass |
| 0.70–0.89 | Capture as `needs_review` or keep as candidate |
| Below 0.70 | Do not create an active commitment; request clarification or retain as an unconfirmed candidate |

These are initial product thresholds, not statistically calibrated probabilities. They must be evaluated against a labeled test set. Confidence never grants external execution authority.

Regardless of score, human review is required when:
- The deadline is ambiguous or contradictory.
- Ownership is unclear and material.
- Workspace classification is uncertain (the Worker flags the item and may propose a transfer; see ADR-013).
- The source appears to be a duplicate with conflicting details.
- The extracted action is consequential.
- The source is incomplete or unavailable.
- A user explicitly requests review.

## 5. Source provenance

For every source-derived commitment, preserve:
- Provider name.
- Provider message/event identifier.
- Source account/connection identifier.
- Source timestamp.
- Workspace association.
- Relevant source excerpt or safely retained evidence, subject to privacy and retention policy.
- Link/reference where supported.
- Extraction run identifier and model/prompt version where appropriate.

Do not copy entire mailboxes or retain unnecessary message content. If a provider source becomes unavailable, preserve the reference and mark source availability accordingly; do not pretend the source was verified.

## 6. Duplicate handling

Duplicate detection may use:
- Provider source identifier.
- Normalized title and description.
- Owner.
- Deadline.
- Workspace.
- Semantic similarity as a secondary signal.

Exact source reprocessing must be idempotent. Similarity-based matches are suggestions, not grounds for destructive merging. Conflicting or uncertain matches require review. Merging must preserve all source links and history.

## 7. Lifecycle

Recommended states:

- `detected`
- `needs_review`
- `confirmed`
- `in_progress`
- `waiting_on_other`
- `completed`
- `cancelled`
- `archived`

`overdue` is a derived condition, not a lifecycle state. A commitment is overdue when its deadline has passed in the relevant timezone and it is not in a terminal state.

### Permitted transitions

- `detected` → `needs_review` or `confirmed`
- `needs_review` → `confirmed`, `cancelled` or remain under review
- `confirmed` → `in_progress`, `waiting_on_other`, `completed` or `cancelled`
- `in_progress` → `waiting_on_other`, `completed` or `cancelled`
- `waiting_on_other` → `in_progress`, `completed` or `cancelled`
- `completed` → reopened only through an explicit user action with an audit event
- `cancelled` → reopened only through an explicit user action with an audit event
- Any eligible record → `archived` through a user-authorized operation

Transitions into `completed` require explicit confirmation by an authorized human user; the Worker cannot perform them (ADR-014).

Invalid transitions must be rejected by domain logic.

## 8. Completion verification

In the MVP, only an authorized human user may mark a commitment `completed`, through explicit confirmation (ADR-014). Evidence supports that decision; it never completes a commitment by itself.

Acceptable completion evidence:
- Explicit user confirmation.
- A user-attached artifact or reference.
- A verified integration event.
- A documented manual completion record.

A generated reminder, draft, model assertion or elapsed deadline is not completion evidence.

A message stating that work is complete is evidence to review, not proof of fulfilment. The Worker may discover and associate possible evidence and recommend completion with an explanation; the recommendation does not change status. Rejected or insufficient evidence leaves the status unchanged. Evidence discovery, evidence assessment and the human completion decision are recorded as separate audit events. Any future deterministic verification must not grant the Worker authority to mark commitments completed.

The system records:
- Which authorized user confirmed completion.
- When it was marked complete.
- Evidence reference.
- Verification method.
- Any review result.

## 9. Deadline and timezone rules

- Store instants in UTC.
- Preserve the source's original date/time wording.
- Preserve the relevant IANA timezone where known.
- Date-only deadlines remain date-only until a time is confirmed; do not silently invent midnight as a user-facing deadline.
- Relative dates are resolved using source timestamp and workspace timezone.
- Ambiguous phrases such as “next Friday” require an explicit resolution rule or user clarification.
- Conflicting dates must be surfaced, not silently reconciled.

## 10. Versioning and corrections

Every material change creates a new commitment version. Preserve previous values and actor, timestamp and reason. Do not silently overwrite deadline, owner, title, source or completion evidence.

## 11. Review outcomes

A review decision must be one of:
- Confirm.
- Correct extracted details.
- Request clarification.
- Mark not a commitment.
- Mark duplicate / link to existing record.
- Reject or cancel.
- Defer review.
- Approve or reject a proposed workspace transfer. The review shows source evidence, proposed destination and extracted commitment details. Approval records a transfer audit entry; rejection leaves the record unchanged (ADR-013).

Store reviewer, decision, timestamp and any explanation.

A workspace-transfer review decision is not a commitment lifecycle status. Proposing, approving or rejecting a transfer does not by itself change the commitment's status (§7).

## 12. Reporting requirements

Daily and weekly reports must distinguish:
- Confirmed commitments.
- Unreviewed candidates.
- Upcoming deadlines.
- Overdue items.
- Waiting-on-other items.
- Completed items.
- Items without a reliable deadline.
- Conflicts or source failures.

Reports must link to the underlying commitment and must not imply that a suggested action was executed.

## 13. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-14 | Original baseline (archived in `history/v1.0.0/`) |
| 1.1.0 | 2026-12-14 | §4 workspace-classification clarification and §11 workspace-transfer review outcome added (ADR-013) |
| 1.2.0 | 2026-12-14 | §7 and §8 completion-authority rules added; completion confirmed by an authorized user only (ADR-014) |
