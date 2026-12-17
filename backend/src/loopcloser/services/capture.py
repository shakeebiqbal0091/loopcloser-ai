"""Worker extraction results: automatic capture (N1) or a Commitment Candidate
(STATE_TRANSITIONS §6.4; ADR-025 D3).

Worker-only shared service functions. They are not exposed over HTTP: in
M2b they are called by tests and the local demo command. The real Worker
(M4) will reach them through the MCP server (M3), each needing approval.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from datetime import timezone as dt_timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from loopcloser.domain.capture import Route, route_extraction
from loopcloser.domain.enums import (
    ActorKind,
    DeadlineBasis,
    DeadlineKind,
    MandatoryReviewFlag,
    Priority,
    ReviewType,
    WorkerCapability,
)
from loopcloser.domain.transitions import CreationPath, RejectionCode, TransitionRejected
from loopcloser.persistence.models import (
    Actor,
    Commitment,
    CommitmentCandidate,
    ReviewItem,
    SourceItem,
    Workspace,
    WorkerRun,
)
from loopcloser.services.commitments import (
    SourceDerivedFields,
    _audit,
    audit_denied,
    create_source_derived_commitment,
)


@dataclass(frozen=True)
class ExtractionResult:
    """One possible commitment the Worker extracted from one source item.

    `confidence` is whatever the Worker reported; it is validated here and
    a missing or invalid score never qualifies for automatic capture."""

    source_item_id: uuid.UUID
    worker_run_id: uuid.UUID
    title: str | None
    confidence: object
    description: str | None = None
    priority: Priority = Priority.NORMAL
    deadline_kind: DeadlineKind = DeadlineKind.NONE
    deadline_date: date | None = None
    deadline_at: datetime | None = None
    deadline_timezone: str | None = None
    deadline_text: str | None = None
    deadline_basis: DeadlineBasis = DeadlineBasis.ABSENT
    flags: frozenset[MandatoryReviewFlag] = field(default_factory=frozenset)


@dataclass(frozen=True)
class CaptureOutcome:
    route: Route
    commitment: Commitment | None = None
    candidate: CommitmentCandidate | None = None
    review_item: ReviewItem | None = None
    reasons: tuple[str, ...] = ()


def _require_worker(session: Session, workspace: Workspace, actor: Actor,
                    result: ExtractionResult) -> None:
    if actor.kind == ActorKind.WORKER:
        return
    rejected = TransitionRejected(
        RejectionCode.ACTOR_NOT_AUTHORIZED,
        "Only the Worker actor records extraction results (N1 or a Candidate).")
    session.rollback()
    audit_denied(session, workspace=workspace, actor=actor, subject_type="source_item",
                 subject_id=result.source_item_id, rejected=rejected,
                 details={"operation": "record_extraction"})
    raise rejected


def _deny(session: Session, workspace: Workspace, actor: Actor, result: ExtractionResult,
          code: RejectionCode, message: str) -> TransitionRejected:
    rejected = TransitionRejected(code, message)
    session.rollback()
    audit_denied(session, workspace=workspace, actor=actor, subject_type="source_item",
                 subject_id=result.source_item_id, rejected=rejected,
                 details={"operation": "record_extraction"})
    return rejected


def record_extraction(session: Session, *, workspace: Workspace, actor: Actor,
                      result: ExtractionResult) -> CaptureOutcome:
    """Route one extraction result: automatic capture at `detected` when every
    D3 condition holds, otherwise a Candidate with an open candidate review.

    Rejected outright (nothing recorded, the attempt audited): any actor other
    than the Worker; a source item or Worker Run outside this workspace; a Worker
    Run that is not commitment capture."""
    _require_worker(session, workspace, actor, result)

    source = session.scalar(select(SourceItem).where(SourceItem.id == result.source_item_id))
    if source is None or source.workspace_id != workspace.id:
        raise _deny(session, workspace, actor, result, RejectionCode.WORKSPACE_MISMATCH,
                    "The source item does not belong to this workspace.")
    if source.provider != "gmail":
        raise _deny(session, workspace, actor, result, RejectionCode.INVALID_INPUT,
                    "Only Gmail source items are supported.")
    run = session.scalar(select(WorkerRun).where(WorkerRun.id == result.worker_run_id))
    if run is None or run.workspace_id != workspace.id:
        raise _deny(session, workspace, actor, result, RejectionCode.WORKSPACE_MISMATCH,
                    "The Worker Run does not belong to this workspace.")
    if run.capability != WorkerCapability.COMMITMENT_CAPTURE.value:
        raise _deny(session, workspace, actor, result, RejectionCode.INVALID_INPUT,
                    "Extraction results come only from a commitment-capture Worker Run.")

    routing = route_extraction(title=result.title, confidence=result.confidence,
                               flags=result.flags,
                               source_available=source.availability == "available")
    title = (result.title or "").strip() or None
    deadline_at = result.deadline_at.astimezone(dt_timezone.utc) if result.deadline_at else None

    if routing.route == Route.AUTOMATIC_CAPTURE:
        assert title is not None
        c = create_source_derived_commitment(
            session, workspace=workspace, actor=actor, path=CreationPath.N1_AUTOMATIC_CAPTURE,
            fields=SourceDerivedFields(
                title=title, description=result.description, priority=result.priority.value,
                deadline_kind=result.deadline_kind.value, deadline_date=result.deadline_date,
                deadline_at=deadline_at, deadline_timezone=result.deadline_timezone,
                deadline_text=result.deadline_text, deadline_basis=result.deadline_basis.value,
                extraction_confidence=routing.confidence, worker_run_id=run.id,
                source_item_id=source.id),
            reason="N1: captured automatically by the Worker",
            audit_details={"extraction_confidence": routing.confidence})
        session.commit()
        return CaptureOutcome(route=routing.route, commitment=c)

    uncertainty: dict[str, object] = {
        "routing_reasons": list(routing.reasons),
        "flags": sorted(f.value for f in result.flags),
    }
    if routing.confidence is None and result.confidence is not None:
        uncertainty["reported_confidence"] = repr(result.confidence)[:100]
    candidate = CommitmentCandidate(
        id=uuid.uuid4(), workspace_id=workspace.id, source_item_id=source.id, worker_run_id=run.id,
        title=title, description=result.description, priority=result.priority.value,
        deadline_kind=result.deadline_kind.value, deadline_date=result.deadline_date,
        deadline_at=deadline_at, deadline_timezone=result.deadline_timezone,
        deadline_text=result.deadline_text, deadline_basis=result.deadline_basis.value,
        extraction_confidence=routing.confidence, uncertainty=uncertainty,
    )
    session.add(candidate)
    session.flush()
    item = ReviewItem(workspace_id=workspace.id, review_type=ReviewType.CANDIDATE_REVIEW.value,
                      candidate_id=candidate.id, created_by_actor_id=actor.id)
    session.add(item)
    session.flush()
    _audit(session, workspace_id=workspace.id, actor=actor, action="candidate_recorded",
           subject_type="candidate", subject_id=candidate.id,
           details={"source_item_id": str(source.id), "worker_run_id": str(run.id),
                    "review_item_id": str(item.id), "routing_reasons": list(routing.reasons)})
    session.commit()
    return CaptureOutcome(route=routing.route, candidate=candidate, review_item=item,
                          reasons=routing.reasons)
