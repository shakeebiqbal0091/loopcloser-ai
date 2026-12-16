"""Commitment operations for M2a: manual creation (N3), listing, status
transitions and history.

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
    TransitionRejected,
    creation_status,
    resolve_transition,
)
from loopcloser.persistence.models import (
    Actor,
    AuditEvent,
    Commitment,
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


def apply_transition(session: Session, *, workspace: Workspace, commitment_id: uuid.UUID,
                     actor: Actor, to_status: CommitmentStatus,
                     expected_status: CommitmentStatus | None, reason: str | None) -> Commitment:
    """Apply one permitted status transition as one human-initiated action.

    On rejection nothing about the commitment changes and no version is
    created. A denied attempt by a non-human Actor is audited (§13)."""
    c = get_commitment(session, workspace, commitment_id, for_update=True)
    current = CommitmentStatus(c.status)
    ever_confirmed = session.scalar(select(exists().where(
        CommitmentVersion.commitment_id == c.id,
        CommitmentVersion.status == CommitmentStatus.CONFIRMED.value,
    ))) or False
    reason = (reason or "").strip() or None
    try:
        t = resolve_transition(current=current, target=to_status, actor=ActorKind(actor.kind),
                               ever_confirmed=ever_confirmed, expected_current=expected_status)
        if t.requirement == Requirement.HUMAN_REASON and reason is None:
            raise TransitionRejected(RejectionCode.MISSING_REASON,
                                     f"{t.code} requires a reason written by the user.")
        if t.requirement in (Requirement.COMMITMENT_REVIEW_CONFIRM, Requirement.COMMITMENT_REVIEW_REJECT):
            raise TransitionRejected(
                RejectionCode.MISSING_DECISION,
                f"{t.code} requires a commitment-review decision. Commitment review is not built yet.",
            )
    except TransitionRejected as rejected:
        session.rollback()
        if actor.kind != ActorKind.HUMAN:
            _audit(session, workspace_id=workspace.id, actor=actor, action="denied_operation",
                   subject_type="commitment", subject_id=commitment_id, outcome="denied",
                   details={"requested_status": to_status.value, "code": rejected.code.value})
            session.commit()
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
        decision = ReviewDecision(
            workspace_id=workspace.id, review_item_id=item.id,
            outcome=ReviewOutcome.CONFIRM_COMPLETION.value,
            decided_by_user_id=actor.user_id, actor_id=actor.id, explanation=reason,
            details={"evidence": [], "verification_method": "explicit_user_confirmation"},
        )
        session.add(decision)
        session.flush()
        decision_id = decision.id
        _audit(session, workspace_id=workspace.id, actor=actor, action="review_decision_recorded",
               subject_type="review_decision", subject_id=decision.id,
               details={"review_item_id": str(item.id), "outcome": decision.outcome})

    c.status = to_status.value
    c.current_version += 1
    c.updated_at = utcnow()
    version = CommitmentVersion(
        workspace_id=workspace.id, commitment_id=c.id, version_number=c.current_version,
        status=c.status, previous_status=current.value, change_code=t.code, actor_id=actor.id,
        reason=reason or f"{t.code}: changed from {current.value} to {to_status.value} by the user",
        review_decision_id=decision_id, snapshot=_snapshot(c),
    )
    session.add(version)
    session.flush()
    _audit(session, workspace_id=workspace.id, actor=actor, action="commitment_status_changed",
           subject_type="commitment", subject_id=c.id,
           details={"transition": t.code, "previous_status": current.value,
                    "new_status": c.status, "commitment_version_id": str(version.id)})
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
