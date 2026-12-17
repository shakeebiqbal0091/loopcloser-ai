"""Commitment operations: manual creation (N3), listing, status transitions,
history, and the shared helpers that record versions, audit events and
review decisions (used by services.review and services.capture).

Every operation is scoped to one workspace that the caller has already been
authorized for, and every lookup filters by that workspace, so a record in
another workspace behaves exactly like a record that does not exist.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from datetime import timezone as dt_timezone
from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from loopcloser.domain.deadlines import Deadline, is_overdue
from loopcloser.domain.enums import (
    ActorKind,
    CommitmentOrigin,
    CommitmentStatus,
    DeadlineBasis,
    DeadlineKind,
    Priority,
    ReviewOutcome,
    ReviewType,
)
from loopcloser.domain.transitions import (
    CreationPath,
    RejectionCode,
    Requirement,
    Transition,
    TransitionRejected,
    creation_status,
    resolve_transition,
)
from loopcloser.persistence.models import (
    Actor,
    AuditEvent,
    Commitment,
    CommitmentSourceLink,
    CommitmentVersion,
    ReviewDecision,
    ReviewItem,
    Workspace,
    WorkspaceMembership,
    utcnow,
)


class NotFound(Exception):
    """The record does not exist or is outside the caller's workspace.
    Both cases look identical to the caller on purpose."""


@dataclass(frozen=True)
class DeadlineInput:
    kind: DeadlineKind
    on_date: date | None = None
    at: datetime | None = None
    timezone: str | None = None
    text: str | None = None


@dataclass(frozen=True)
class NewCommitment:
    title: str
    description: str | None = None
    priority: Priority = Priority.NORMAL
    deadline: DeadlineInput | None = None


# ---------------------------------------------------------------- workspaces

def workspaces_for_user(session: Session, user_id: uuid.UUID) -> list[Workspace]:
    stmt = (
        select(Workspace)
        .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
        .where(WorkspaceMembership.user_id == user_id)
        .order_by(Workspace.type, Workspace.name)
    )
    return list(session.scalars(stmt))


def authorized_workspace(session: Session, user_id: uuid.UUID, workspace_id: uuid.UUID) -> Workspace:
    """Return the workspace only if the user is a member (the only path from a
    User to workspace data, DOMAIN_MODEL §4.1)."""
    stmt = (
        select(Workspace)
        .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
        .where(Workspace.id == workspace_id, WorkspaceMembership.user_id == user_id)
    )
    workspace = session.scalar(stmt)
    if workspace is None:
        raise NotFound("Workspace not found.")
    return workspace


# --------------------------------------------------------------- commitments

def deadline_of(c: Commitment) -> Deadline:
    return Deadline(DeadlineKind(c.deadline_kind), c.deadline_date, c.deadline_at)


def overdue(c: Commitment, workspace: Workspace, now: datetime | None = None) -> bool:
    return is_overdue(CommitmentStatus(c.status), deadline_of(c), now or utcnow(), workspace.timezone)


def _snapshot(c: Commitment) -> dict[str, Any]:
    return {
        "title": c.title,
        "description": c.description,
        "status": c.status,
        "priority": c.priority,
        "origin": c.origin,
        "deadline_kind": c.deadline_kind,
        "deadline_date": c.deadline_date.isoformat() if c.deadline_date else None,
        "deadline_at": c.deadline_at.isoformat() if c.deadline_at else None,
        "deadline_timezone": c.deadline_timezone,
        "deadline_text": c.deadline_text,
        "deadline_basis": c.deadline_basis,
        "extraction_confidence": c.extraction_confidence,
        "worker_run_id": str(c.worker_run_id) if c.worker_run_id else None,
    }


def _audit(session: Session, *, workspace_id: uuid.UUID, actor: Actor, action: str,
           subject_type: str, subject_id: uuid.UUID, outcome: str = "succeeded",
           details: dict[str, Any] | None = None) -> None:
    session.add(AuditEvent(
        workspace_id=workspace_id, actor_id=actor.id, action=action,
        subject_type=subject_type, subject_id=subject_id, outcome=outcome,
        details=details or {},
    ))


def create_manual_commitment(session: Session, *, workspace: Workspace, actor: Actor,
                             data: NewCommitment) -> Commitment:
    """N3: an authorized human creates a commitment directly at `confirmed`.
    Marked manual; claims no external source; no Review Item."""
    status = creation_status(CreationPath.N3_MANUAL, ActorKind(actor.kind))
    c = Commitment(
        id=uuid.uuid4(), workspace_id=workspace.id, title=data.title,
        description=data.description, status=status.value, priority=data.priority.value,
        origin=CommitmentOrigin.MANUAL.value, current_version=1,
    )
    d = data.deadline
    if d is None or d.kind == DeadlineKind.NONE:
        c.deadline_kind, c.deadline_basis = DeadlineKind.NONE.value, DeadlineBasis.ABSENT.value
        c.deadline_text = d.text if d else None
    else:
        # The user typed this deadline themselves: it is user-confirmed, and
        # nothing about it is inferred.
        c.deadline_kind, c.deadline_basis = d.kind.value, DeadlineBasis.USER_CONFIRMED.value
        # Instants are stored in UTC; the original timezone is kept alongside.
        c.deadline_date = d.on_date
        c.deadline_at = d.at.astimezone(dt_timezone.utc) if d.at else None
        c.deadline_timezone, c.deadline_text = d.timezone, d.text
    session.add(c)
    session.flush()
    version = CommitmentVersion(
        workspace_id=workspace.id, commitment_id=c.id, version_number=1,
        status=c.status, previous_status=None, change_code=CreationPath.N3_MANUAL.value,
        actor_id=actor.id, reason="Created manually by the user", snapshot=_snapshot(c),
    )
    session.add(version)
    session.flush()
    _audit(session, workspace_id=workspace.id, actor=actor, action="commitment_created",
           subject_type="commitment", subject_id=c.id,
           details={"creation_path": "N3", "commitment_version_id": str(version.id)})
    session.commit()
    return c


@dataclass(frozen=True)
class SourceDerivedFields:
    """Fields a source-derived commitment takes from its extraction."""

    title: str
    description: str | None
    priority: str
    deadline_kind: str
    deadline_date: date | None
    deadline_at: datetime | None
    deadline_timezone: str | None
    deadline_text: str | None
    deadline_basis: str
    extraction_confidence: float | None
    worker_run_id: uuid.UUID
    source_item_id: uuid.UUID


def create_source_derived_commitment(session: Session, *, workspace: Workspace, actor: Actor,
                                     path: CreationPath, fields: SourceDerivedFields, reason: str,
                                     decision_id: uuid.UUID | None = None,
                                     audit_details: dict[str, Any] | None = None) -> Commitment:
    """N1 (Worker, `detected`) or N4 (human promotion, `confirmed`). Keeps the
    extraction's source provenance through a provenance link. Does not commit."""
    status = creation_status(path, ActorKind(actor.kind))
    c = Commitment(
        id=uuid.uuid4(), workspace_id=workspace.id, title=fields.title,
        description=fields.description, status=status.value, priority=fields.priority,
        origin=CommitmentOrigin.SOURCE_DERIVED.value, deadline_kind=fields.deadline_kind,
        deadline_date=fields.deadline_date, deadline_at=fields.deadline_at,
        deadline_timezone=fields.deadline_timezone, deadline_text=fields.deadline_text,
        deadline_basis=fields.deadline_basis, extraction_confidence=fields.extraction_confidence,
        worker_run_id=fields.worker_run_id, current_version=1,
    )
    session.add(c)
    session.flush()
    session.add(CommitmentSourceLink(workspace_id=workspace.id, commitment_id=c.id,
                                     source_item_id=fields.source_item_id, purpose="provenance"))
    version = CommitmentVersion(
        workspace_id=workspace.id, commitment_id=c.id, version_number=1, status=c.status,
        previous_status=None, change_code=path.value, actor_id=actor.id, reason=reason,
        review_decision_id=decision_id, snapshot=_snapshot(c),
    )
    session.add(version)
    session.flush()
    _audit(session, workspace_id=workspace.id, actor=actor, action="commitment_created",
           subject_type="commitment", subject_id=c.id,
           details={"creation_path": path.value, "commitment_version_id": str(version.id),
                    "source_item_id": str(fields.source_item_id),
                    "worker_run_id": str(fields.worker_run_id),
                    "review_decision_id": str(decision_id) if decision_id else None,
                    **(audit_details or {})})
    return c


def source_links(session: Session, workspace: Workspace, c: Commitment) -> list[CommitmentSourceLink]:
    return list(session.scalars(select(CommitmentSourceLink).where(
        CommitmentSourceLink.commitment_id == c.id,
        CommitmentSourceLink.workspace_id == workspace.id).order_by(CommitmentSourceLink.created_at)))


def list_commitments(session: Session, workspace: Workspace) -> list[Commitment]:
    stmt = (select(Commitment).where(Commitment.workspace_id == workspace.id)
            .order_by(Commitment.created_at))
    return list(session.scalars(stmt))


def get_commitment(session: Session, workspace: Workspace, commitment_id: uuid.UUID,
                   *, for_update: bool = False) -> Commitment:
    stmt = select(Commitment).where(
        Commitment.id == commitment_id, Commitment.workspace_id == workspace.id
    )
    if for_update:
        stmt = stmt.with_for_update()
    c = session.scalar(stmt)
    if c is None:
        raise NotFound("Commitment not found.")
    return c


def ever_confirmed(session: Session, c: Commitment) -> bool:
    return bool(session.scalar(select(exists().where(
        CommitmentVersion.commitment_id == c.id,
        CommitmentVersion.status == CommitmentStatus.CONFIRMED.value,
    ))))


def audit_denied(session: Session, *, workspace: Workspace, actor: Actor, subject_type: str,
                 subject_id: uuid.UUID, rejected: TransitionRejected,
                 details: dict[str, Any] | None = None) -> None:
    """Record a refused operation by a non-human Actor in its own transaction
    (security-relevant, STATE_TRANSITIONS §13). Humans' rejections are not
    audited. Call after rolling back the refused work."""
    if actor.kind == ActorKind.HUMAN:
        return
    _audit(session, workspace_id=workspace.id, actor=actor, action="denied_operation",
           subject_type=subject_type, subject_id=subject_id, outcome="denied",
           details={"code": rejected.code.value, **(details or {})})
    session.commit()


def open_commitment_review(session: Session, *, workspace: Workspace, c: Commitment,
                           actor: Actor) -> ReviewItem:
    """Open the commitment's review (ADR-025 D2). The database allows at most
    one open commitment review per commitment."""
    item = ReviewItem(workspace_id=workspace.id, review_type=ReviewType.COMMITMENT_REVIEW.value,
                      commitment_id=c.id, created_by_actor_id=actor.id)
    session.add(item)
    session.flush()
    _audit(session, workspace_id=workspace.id, actor=actor, action="review_requested",
           subject_type="review_item", subject_id=item.id,
           details={"review_type": item.review_type, "commitment_id": str(c.id)})
    return item


def current_decision_id(session: Session, item: ReviewItem) -> uuid.UUID | None:
    superseded = select(ReviewDecision.supersedes_decision_id).where(
        ReviewDecision.review_item_id == item.id,
        ReviewDecision.supersedes_decision_id.is_not(None))
    return session.scalar(select(ReviewDecision.id).where(
        ReviewDecision.review_item_id == item.id, ReviewDecision.id.not_in(superseded)))


def record_review_decision(session: Session, *, workspace: Workspace, item: ReviewItem,
                           actor: Actor, outcome: ReviewOutcome, explanation: str | None,
                           details: dict[str, Any] | None = None) -> ReviewDecision:
    """Record a human's decision on a review item. It supersedes the item's
    current decision; the database re-checks the actor, outcome and chain."""
    decision = ReviewDecision(
        workspace_id=workspace.id, review_item_id=item.id, outcome=outcome.value,
        decided_by_user_id=actor.user_id, actor_id=actor.id, explanation=explanation,
        supersedes_decision_id=current_decision_id(session, item), details=details or {},
    )
    session.add(decision)
    session.flush()
    session.refresh(item)  # is_open is maintained by the database trigger
    _audit(session, workspace_id=workspace.id, actor=actor, action="review_decision_recorded",
           subject_type="review_decision", subject_id=decision.id,
           details={"review_item_id": str(item.id), "review_type": item.review_type,
                    "outcome": decision.outcome,
                    "supersedes_decision_id": str(decision.supersedes_decision_id)
                    if decision.supersedes_decision_id else None})
    return decision


def record_transition(session: Session, *, workspace: Workspace, c: Commitment, actor: Actor,
                      transition: Transition, reason: str | None,
                      decision_id: uuid.UUID | None = None) -> CommitmentVersion:
    """Write one permitted transition: new status, a version and a status-change
    audit event. Moving into `needs_review` (T1, T16) opens the commitment's
    review in the same action (ADR-025 D2). Does not commit."""
    previous = c.status
    c.status = transition.to_status.value
    c.current_version += 1
    c.updated_at = utcnow()
    version = CommitmentVersion(
        workspace_id=workspace.id, commitment_id=c.id, version_number=c.current_version,
        status=c.status, previous_status=previous, change_code=transition.code, actor_id=actor.id,
        reason=reason or f"{transition.code}: changed from {previous} to {c.status}",
        review_decision_id=decision_id, snapshot=_snapshot(c),
    )
    session.add(version)
    session.flush()
    _audit(session, workspace_id=workspace.id, actor=actor, action="commitment_status_changed",
           subject_type="commitment", subject_id=c.id,
           details={"transition": transition.code, "previous_status": previous,
                    "new_status": c.status, "commitment_version_id": str(version.id),
                    "review_decision_id": str(decision_id) if decision_id else None})
    if transition.to_status == CommitmentStatus.NEEDS_REVIEW:
        open_commitment_review(session, workspace=workspace, c=c, actor=actor)
    return version


def apply_transition(session: Session, *, workspace: Workspace, commitment_id: uuid.UUID,
                     actor: Actor, to_status: CommitmentStatus,
                     expected_status: CommitmentStatus | None, reason: str | None) -> Commitment:
    """Apply one permitted status transition as one human-initiated action
    (or the Worker's T1).

    T3 and T4 are refused here: they happen only through a commitment-review
    decision (services.review). On rejection nothing about the commitment
    changes and no version is created. A denied attempt by a non-human Actor
    is audited (§13)."""
    c = get_commitment(session, workspace, commitment_id, for_update=True)
    current = CommitmentStatus(c.status)
    reason = (reason or "").strip() or None
    try:
        t = resolve_transition(current=current, target=to_status, actor=ActorKind(actor.kind),
                               ever_confirmed=ever_confirmed(session, c),
                               expected_current=expected_status)
        if t.requirement == Requirement.HUMAN_REASON and reason is None:
            raise TransitionRejected(RejectionCode.MISSING_REASON,
                                     f"{t.code} requires a reason written by the user.")
        if t.requirement in (Requirement.COMMITMENT_REVIEW_CONFIRM, Requirement.COMMITMENT_REVIEW_REJECT):
            raise TransitionRejected(
                RejectionCode.MISSING_DECISION,
                f"{t.code} happens only through a commitment-review decision: use "
                "POST /workspaces/{workspace_id}/commitments/{commitment_id}/review-decisions.",
            )
    except TransitionRejected as rejected:
        session.rollback()
        audit_denied(session, workspace=workspace, actor=actor, subject_type="commitment",
                     subject_id=commitment_id, rejected=rejected,
                     details={"requested_status": to_status.value})
        raise

    decision_id: uuid.UUID | None = None
    if t.requirement == Requirement.COMPLETION_DECISION:
        # Direct user completion still leaves a human completion decision: a
        # completion-confirmation Review Item created and resolved in this
        # same action (DOMAIN_MODEL §4.6; ADR-014).
        item = ReviewItem(workspace_id=workspace.id,
                          review_type=ReviewType.COMPLETION_CONFIRMATION.value,
                          commitment_id=c.id, created_by_actor_id=actor.id)
        session.add(item)
        session.flush()
        decision = record_review_decision(
            session, workspace=workspace, item=item, actor=actor,
            outcome=ReviewOutcome.CONFIRM_COMPLETION, explanation=reason,
            details={"evidence": [], "verification_method": "explicit_user_confirmation"})
        decision_id = decision.id

    record_transition(session, workspace=workspace, c=c, actor=actor, transition=t,
                      reason=reason or f"{t.code}: changed from {current.value} to {to_status.value} by the user",
                      decision_id=decision_id)
    session.commit()
    return c


def history(session: Session, workspace: Workspace,
            commitment_id: uuid.UUID) -> tuple[list[CommitmentVersion], list[AuditEvent]]:
    c = get_commitment(session, workspace, commitment_id)
    versions = list(session.scalars(
        select(CommitmentVersion).where(CommitmentVersion.commitment_id == c.id,
                                        CommitmentVersion.workspace_id == workspace.id)
        .order_by(CommitmentVersion.version_number)))
    events = list(session.scalars(
        select(AuditEvent).where(AuditEvent.workspace_id == workspace.id,
                                 AuditEvent.subject_type == "commitment",
                                 AuditEvent.subject_id == c.id)
        .order_by(AuditEvent.occurred_at)))
    return versions, events
