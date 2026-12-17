"""Human review decisions: commitment review (T3, T4, defer; T2-b and C1) and
candidate review (promote N4, not a commitment, defer). DOMAIN_MODEL §4.5;
STATE_TRANSITIONS §7, §10; ADR-025.

Only a human Actor decides. Every decision is an immutable Review Decision
that supersedes the item's current one; status changes made by a decision
reference it from their Commitment Version.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from loopcloser.domain.enums import ActorKind, CommitmentStatus, ReviewOutcome, ReviewType
from loopcloser.domain.review import COMMITMENT_REVIEW_TARGET, check_outcome
from loopcloser.domain.transitions import (
    CreationPath,
    RejectionCode,
    TransitionRejected,
    resolve_transition,
)
from loopcloser.persistence.models import (
    Actor,
    Commitment,
    CommitmentCandidate,
    ReviewDecision,
    ReviewItem,
    Workspace,
)
from loopcloser.services.commitments import (
    NotFound,
    SourceDerivedFields,
    audit_denied,
    create_source_derived_commitment,
    current_decision_id,
    ever_confirmed,
    get_commitment,
    record_review_decision,
    record_transition,
)


@dataclass(frozen=True)
class CommitmentReviewResult:
    commitment: Commitment
    review_item: ReviewItem
    decision: ReviewDecision


@dataclass(frozen=True)
class CandidateReviewResult:
    candidate: CommitmentCandidate
    review_item: ReviewItem
    decision: ReviewDecision
    commitment: Commitment | None


def _require_human(session: Session, workspace: Workspace, actor: Actor, subject_type: str,
                   subject_id: uuid.UUID, outcome: ReviewOutcome) -> None:
    if actor.kind == ActorKind.HUMAN:
        return
    rejected = TransitionRejected(RejectionCode.ACTOR_NOT_AUTHORIZED,
                                  "Only a human user can decide a review.")
    session.rollback()
    audit_denied(session, workspace=workspace, actor=actor, subject_type=subject_type,
                 subject_id=subject_id, rejected=rejected,
                 details={"operation": "review_decision", "outcome": outcome.value})
    raise rejected


def open_commitment_review_item(session: Session, workspace: Workspace,
                                commitment_id: uuid.UUID) -> ReviewItem | None:
    return session.scalar(select(ReviewItem).where(
        ReviewItem.workspace_id == workspace.id, ReviewItem.commitment_id == commitment_id,
        ReviewItem.review_type == ReviewType.COMMITMENT_REVIEW.value, ReviewItem.is_open))


def decide_commitment_review(session: Session, *, workspace: Workspace, commitment_id: uuid.UUID,
                             actor: Actor, outcome: ReviewOutcome,
                             expected_status: CommitmentStatus,
                             explanation: str | None) -> CommitmentReviewResult:
    """Decide a commitment's review.

    - `needs_review`: decides the open review. *confirm* applies T3, *reject or
      cancel* applies T4, *defer* changes no status and keeps it open.
    - `detected`: *confirm* is T2-b and *reject or cancel* is C1. Both apply T1
      (which opens the review, D2), then the decision, then T3 or T4, as one
      action. C1 requires an explanation. *defer* is not available: a
      `detected` commitment has no review to defer.
    Any other status is rejected. Nothing changes on rejection."""
    _require_human(session, workspace, actor, "commitment", commitment_id, outcome)
    explanation = (explanation or "").strip() or None
    c = get_commitment(session, workspace, commitment_id, for_update=True)
    current = CommitmentStatus(c.status)
    try:
        if current != expected_status:
            raise TransitionRejected(
                RejectionCode.STALE_STATUS,
                f"The commitment is now '{current}', not '{expected_status}'. Reload it and try again.")
        if current == CommitmentStatus.DETECTED:
            if outcome == ReviewOutcome.DEFER:
                raise TransitionRejected(
                    RejectionCode.NOT_PERMITTED,
                    "A 'detected' commitment has no review to defer. Confirm or reject it, "
                    "or move it to 'needs_review' first.")
            check_outcome(ReviewType.COMMITMENT_REVIEW, outcome, explanation,
                          explanation_required=outcome == ReviewOutcome.REJECT_OR_CANCEL)
            path = "T2-b" if outcome == ReviewOutcome.CONFIRM else "C1"
            t1 = resolve_transition(current=current, target=CommitmentStatus.NEEDS_REVIEW,
                                    actor=ActorKind.HUMAN, ever_confirmed=False)
            record_transition(session, workspace=workspace, c=c, actor=actor, transition=t1,
                              reason=f"T1: review requested by the user ({path})")
            current = CommitmentStatus.NEEDS_REVIEW
        elif current == CommitmentStatus.NEEDS_REVIEW:
            check_outcome(ReviewType.COMMITMENT_REVIEW, outcome, explanation)
        else:
            raise TransitionRejected(
                RejectionCode.NOT_PERMITTED,
                f"A '{current}' commitment is not under commitment review.")

        item = open_commitment_review_item(session, workspace, c.id)
        if item is None:
            raise TransitionRejected(RejectionCode.MISSING_DECISION,
                                     "This commitment has no open commitment review.")
        decision = record_review_decision(session, workspace=workspace, item=item, actor=actor,
                                          outcome=outcome, explanation=explanation)
        target = COMMITMENT_REVIEW_TARGET.get(outcome)
        if target is not None:
            t = resolve_transition(current=current, target=target, actor=ActorKind.HUMAN,
                                   ever_confirmed=ever_confirmed(session, c))
            record_transition(session, workspace=workspace, c=c, actor=actor, transition=t,
                              reason=f"{t.code}: commitment review '{outcome.value}' by the user",
                              decision_id=decision.id)
    except TransitionRejected:
        session.rollback()
        raise
    session.commit()
    return CommitmentReviewResult(commitment=c, review_item=item, decision=decision)


def get_candidate(session: Session, workspace: Workspace, candidate_id: uuid.UUID,
                  *, for_update: bool = False) -> CommitmentCandidate:
    stmt = select(CommitmentCandidate).where(CommitmentCandidate.id == candidate_id,
                                             CommitmentCandidate.workspace_id == workspace.id)
    if for_update:
        stmt = stmt.with_for_update()
    candidate = session.scalar(stmt)
    if candidate is None:
        raise NotFound("Candidate not found.")
    return candidate


def candidate_review_item(session: Session, workspace: Workspace,
                          candidate: CommitmentCandidate) -> ReviewItem | None:
    return session.scalar(select(ReviewItem).where(
        ReviewItem.workspace_id == workspace.id, ReviewItem.candidate_id == candidate.id,
        ReviewItem.review_type == ReviewType.CANDIDATE_REVIEW.value))


def list_candidates(session: Session, workspace: Workspace) -> list[CommitmentCandidate]:
    return list(session.scalars(select(CommitmentCandidate).where(
        CommitmentCandidate.workspace_id == workspace.id).order_by(CommitmentCandidate.created_at)))


def decide_candidate_review(session: Session, *, workspace: Workspace, candidate_id: uuid.UUID,
                            actor: Actor, outcome: ReviewOutcome,
                            explanation: str | None) -> CandidateReviewResult:
    """Decide a Candidate's review. *promote* creates a commitment at
    `confirmed` (N4) whose first version references the decision; *not a
    commitment* requires an explanation; *defer* keeps the review open.
    A Candidate is promoted at most once and is never edited."""
    _require_human(session, workspace, actor, "candidate", candidate_id, outcome)
    explanation = (explanation or "").strip() or None
    candidate = get_candidate(session, workspace, candidate_id, for_update=True)
    try:
        check_outcome(ReviewType.CANDIDATE_REVIEW, outcome, explanation)
        item = candidate_review_item(session, workspace, candidate)
        if item is None:
            raise TransitionRejected(RejectionCode.MISSING_DECISION, "This candidate has no review.")
        if candidate.promoted_commitment_id is not None:
            raise TransitionRejected(RejectionCode.ALREADY_PROMOTED,
                                     "This candidate has already been promoted.")
        if not item.is_open:
            raise TransitionRejected(RejectionCode.ALREADY_RESOLVED,
                                     "This candidate's review is already resolved.")
        if outcome == ReviewOutcome.PROMOTE and not (candidate.title or "").strip():
            raise TransitionRejected(
                RejectionCode.INVALID_INPUT,
                "This candidate has no title and cannot be promoted as it is. Correcting "
                "details is not available yet; mark it not a commitment or defer it.")
        decision = record_review_decision(session, workspace=workspace, item=item, actor=actor,
                                          outcome=outcome, explanation=explanation)
        commitment: Commitment | None = None
        if outcome == ReviewOutcome.PROMOTE:
            assert candidate.title is not None
            commitment = create_source_derived_commitment(
                session, workspace=workspace, actor=actor, path=CreationPath.N4_PROMOTION,
                fields=SourceDerivedFields(
                    title=candidate.title, description=candidate.description,
                    priority=candidate.priority, deadline_kind=candidate.deadline_kind,
                    deadline_date=candidate.deadline_date, deadline_at=candidate.deadline_at,
                    deadline_timezone=candidate.deadline_timezone,
                    deadline_text=candidate.deadline_text, deadline_basis=candidate.deadline_basis,
                    extraction_confidence=candidate.extraction_confidence,
                    worker_run_id=candidate.worker_run_id, source_item_id=candidate.source_item_id),
                reason="N4: promoted from a candidate by the user", decision_id=decision.id,
                audit_details={"candidate_id": str(candidate.id)})
            candidate.promoted_commitment_id = commitment.id
            session.flush()
    except TransitionRejected:
        session.rollback()
        raise
    session.commit()
    return CandidateReviewResult(candidate=candidate, review_item=item, decision=decision,
                                 commitment=commitment)


def candidate_review_state(session: Session, workspace: Workspace,
                           candidate: CommitmentCandidate) -> tuple[str, ReviewItem | None, str | None]:
    """Derived review state (DOMAIN_MODEL §5.4 [R]): awaiting_review, deferred,
    promoted or not_a_commitment. Returns (state, item, current outcome)."""
    item = candidate_review_item(session, workspace, candidate)
    outcome = None
    if item is not None:
        decision_id = current_decision_id(session, item)
        if decision_id is not None:
            outcome = session.get(ReviewDecision, decision_id).outcome  # type: ignore[union-attr]
    state = {None: "awaiting_review", "defer": "deferred", "promote": "promoted",
             "not_a_commitment": "not_a_commitment"}.get(outcome, outcome or "awaiting_review")
    return state, item, outcome


def list_review_items(session: Session, workspace: Workspace, *, open_only: bool) -> list[ReviewItem]:
    """The workspace's review queue. Deferred items count as open; resolved
    items are excluded when open_only."""
    stmt = select(ReviewItem).where(ReviewItem.workspace_id == workspace.id)
    if open_only:
        stmt = stmt.where(ReviewItem.is_open)
    return list(session.scalars(stmt.order_by(ReviewItem.created_at)))
