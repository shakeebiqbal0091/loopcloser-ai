"""HTTP endpoints. Every commitment route is nested under a workspace the
caller must belong to; workspace context is always explicit."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from loopcloser.api.identity import current_user
from loopcloser.api.schemas import (
    AuditEventOut,
    CandidateDecisionIn,
    CandidateDecisionOut,
    CandidateOut,
    CommitmentCreate,
    CommitmentReviewDecisionIn,
    CommitmentReviewDecisionOut,
    CommitmentOut,
    DeadlineOut,
    ErrorOut,
    HistoryOut,
    ReviewItemOut,
    TransitionIn,
    VersionOut,
    WorkspaceOut,
)
from loopcloser.domain.enums import CommitmentStatus, DeadlineKind, ReviewOutcome
from loopcloser.domain.transitions import RejectionCode, TransitionRejected
from loopcloser.persistence.db import get_session
from loopcloser.persistence.models import Commitment, CommitmentCandidate, ReviewItem, User, Workspace
from loopcloser.services import commitments as svc
from loopcloser.services import review as review_svc
from loopcloser.services.accounts import human_actor

router = APIRouter()

REJECTION_STATUS = {
    RejectionCode.ACTOR_NOT_AUTHORIZED: status.HTTP_403_FORBIDDEN,
    RejectionCode.MISSING_REASON: status.HTTP_422_UNPROCESSABLE_CONTENT,
    RejectionCode.MISSING_EXPLANATION: status.HTTP_422_UNPROCESSABLE_CONTENT,
    RejectionCode.INVALID_INPUT: status.HTTP_422_UNPROCESSABLE_CONTENT,
}
ERRORS = {401: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}}
DECISION_ERRORS = {**ERRORS, 403: {"model": ErrorOut}, 409: {"model": ErrorOut}, 422: {"model": ErrorOut}}


def _not_found(exc: svc.NotFound) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": str(exc)})


def _rejected(exc: TransitionRejected) -> HTTPException:
    return HTTPException(REJECTION_STATUS.get(exc.code, status.HTTP_409_CONFLICT),
                         detail={"code": exc.code.value, "message": exc.message})


def workspace_for(
    workspace_id: uuid.UUID,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> Workspace:
    try:
        return svc.authorized_workspace(session, user.id, workspace_id)
    except svc.NotFound as exc:
        raise _not_found(exc) from None


def _out(c: Commitment, ws: Workspace) -> CommitmentOut:
    return CommitmentOut(
        id=c.id, workspace_id=c.workspace_id, title=c.title, description=c.description,
        status=c.status, priority=c.priority, origin=c.origin,
        deadline=DeadlineOut(kind=c.deadline_kind, date=c.deadline_date, at=c.deadline_at,
                             timezone=c.deadline_timezone, text=c.deadline_text,
                             basis=c.deadline_basis),
        overdue=svc.overdue(c, ws), extraction_confidence=c.extraction_confidence,
        current_version=c.current_version,
        created_at=c.created_at, updated_at=c.updated_at,
    )


@router.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/me/workspaces", response_model=list[WorkspaceOut], tags=["workspaces"], responses=ERRORS)
def my_workspaces(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return svc.workspaces_for_user(session, user.id)


@router.post("/workspaces/{workspace_id}/commitments", response_model=CommitmentOut,
             status_code=201, tags=["commitments"], responses=ERRORS)
def create_commitment(body: CommitmentCreate, ws: Workspace = Depends(workspace_for),
                      user: User = Depends(current_user), session: Session = Depends(get_session)):
    """Create a commitment manually. It starts at `confirmed` (N3)."""
    d = body.deadline
    deadline = None if d is None else svc.DeadlineInput(
        kind=DeadlineKind(d.kind), on_date=d.date, at=d.at, timezone=d.timezone, text=d.text)
    c = svc.create_manual_commitment(
        session, workspace=ws, actor=human_actor(session, user.id),
        data=svc.NewCommitment(title=body.title, description=body.description,
                               priority=body.priority, deadline=deadline))
    return _out(c, ws)


@router.get("/workspaces/{workspace_id}/commitments", response_model=list[CommitmentOut],
            tags=["commitments"], responses=ERRORS)
def list_commitments(ws: Workspace = Depends(workspace_for), session: Session = Depends(get_session)):
    return [_out(c, ws) for c in svc.list_commitments(session, ws)]


@router.get("/workspaces/{workspace_id}/commitments/{commitment_id}", response_model=CommitmentOut,
            tags=["commitments"], responses=ERRORS)
def get_commitment(commitment_id: uuid.UUID, ws: Workspace = Depends(workspace_for),
                   session: Session = Depends(get_session)):
    try:
        return _out(svc.get_commitment(session, ws, commitment_id), ws)
    except svc.NotFound as exc:
        raise _not_found(exc) from None


@router.post("/workspaces/{workspace_id}/commitments/{commitment_id}/transitions",
             response_model=CommitmentOut, tags=["commitments"],
             responses={**ERRORS, 403: {"model": ErrorOut}, 409: {"model": ErrorOut}})
def change_status(commitment_id: uuid.UUID, body: TransitionIn,
                  ws: Workspace = Depends(workspace_for), user: User = Depends(current_user),
                  session: Session = Depends(get_session)):
    """Change a commitment's status. Only the approved transitions are allowed.
    Completing records your completion decision; reopening and archiving need a reason.
    Confirming or rejecting under review (T3, T4) uses the review-decisions endpoint."""
    try:
        c = svc.apply_transition(session, workspace=ws, commitment_id=commitment_id,
                                 actor=human_actor(session, user.id), to_status=body.to_status,
                                 expected_status=body.expected_status, reason=body.reason)
    except svc.NotFound as exc:
        raise _not_found(exc) from None
    except TransitionRejected as exc:
        raise _rejected(exc) from None
    return _out(c, ws)


@router.get("/workspaces/{workspace_id}/commitments/{commitment_id}/history",
            response_model=HistoryOut, tags=["commitments"], responses=ERRORS)
def commitment_history(commitment_id: uuid.UUID, ws: Workspace = Depends(workspace_for),
                       session: Session = Depends(get_session)):
    try:
        versions, events = svc.history(session, ws, commitment_id)
    except svc.NotFound as exc:
        raise _not_found(exc) from None
    return HistoryOut(versions=[VersionOut.model_validate(v) for v in versions],
                      audit_events=[AuditEventOut.model_validate(e) for e in events])


def _review_item_out(session: Session, item: ReviewItem) -> ReviewItemOut:
    decision_id = svc.current_decision_id(session, item)
    outcome = None
    if decision_id is not None:
        outcome = session.get(svc.ReviewDecision, decision_id).outcome  # type: ignore[union-attr]
    return ReviewItemOut(id=item.id, workspace_id=item.workspace_id, review_type=item.review_type,
                         commitment_id=item.commitment_id, candidate_id=item.candidate_id,
                         open=item.is_open, current_outcome=outcome, created_at=item.created_at)


def _candidate_out(session: Session, ws: Workspace, cand: CommitmentCandidate) -> CandidateOut:
    state, item, _ = review_svc.candidate_review_state(session, ws, cand)
    return CandidateOut(
        id=cand.id, workspace_id=cand.workspace_id, title=cand.title, description=cand.description,
        priority=cand.priority,
        deadline=DeadlineOut(kind=cand.deadline_kind, date=cand.deadline_date, at=cand.deadline_at,
                             timezone=cand.deadline_timezone, text=cand.deadline_text,
                             basis=cand.deadline_basis),
        extraction_confidence=cand.extraction_confidence, uncertainty=cand.uncertainty,
        source_item_id=cand.source_item_id, worker_run_id=cand.worker_run_id,
        review_state=state, review_item_id=item.id if item else None,  # type: ignore[arg-type]
        promoted_commitment_id=cand.promoted_commitment_id, created_at=cand.created_at)


@router.get("/workspaces/{workspace_id}/review-items", response_model=list[ReviewItemOut],
            tags=["review"], responses=ERRORS)
def review_queue(open: bool = True, ws: Workspace = Depends(workspace_for),
                 session: Session = Depends(get_session)):
    """The workspace's review queue. With open=true (the default), only items
    still awaiting a decision, including deferred ones."""
    return [_review_item_out(session, i) for i in review_svc.list_review_items(session, ws, open_only=open)]


@router.get("/workspaces/{workspace_id}/candidates", response_model=list[CandidateOut],
            tags=["review"], responses=ERRORS)
def list_candidates(ws: Workspace = Depends(workspace_for), session: Session = Depends(get_session)):
    """Possible commitments the Worker found that need your review."""
    return [_candidate_out(session, ws, c) for c in review_svc.list_candidates(session, ws)]


@router.get("/workspaces/{workspace_id}/candidates/{candidate_id}", response_model=CandidateOut,
            tags=["review"], responses=ERRORS)
def get_candidate(candidate_id: uuid.UUID, ws: Workspace = Depends(workspace_for),
                  session: Session = Depends(get_session)):
    try:
        return _candidate_out(session, ws, review_svc.get_candidate(session, ws, candidate_id))
    except svc.NotFound as exc:
        raise _not_found(exc) from None


@router.post("/workspaces/{workspace_id}/candidates/{candidate_id}/decisions",
             response_model=CandidateDecisionOut, tags=["review"], responses=DECISION_ERRORS)
def decide_candidate(candidate_id: uuid.UUID, body: CandidateDecisionIn,
                     ws: Workspace = Depends(workspace_for), user: User = Depends(current_user),
                     session: Session = Depends(get_session)):
    """Decide a candidate: promote it to a confirmed commitment, mark it not a
    commitment (explanation required), or defer the decision."""
    try:
        result = review_svc.decide_candidate_review(
            session, workspace=ws, candidate_id=candidate_id, actor=human_actor(session, user.id),
            outcome=ReviewOutcome(body.outcome), explanation=body.explanation)
    except svc.NotFound as exc:
        raise _not_found(exc) from None
    except TransitionRejected as exc:
        raise _rejected(exc) from None
    return CandidateDecisionOut(
        candidate=_candidate_out(session, ws, result.candidate), decision_id=result.decision.id,
        commitment=_out(result.commitment, ws) if result.commitment else None)


@router.post("/workspaces/{workspace_id}/commitments/{commitment_id}/review-decisions",
             response_model=CommitmentReviewDecisionOut, tags=["review"], responses=DECISION_ERRORS)
def decide_commitment_review(commitment_id: uuid.UUID, body: CommitmentReviewDecisionIn,
                             ws: Workspace = Depends(workspace_for), user: User = Depends(current_user),
                             session: Session = Depends(get_session)):
    """Decide a commitment's review: confirm, reject or cancel, or defer.
    A 'detected' commitment can be confirmed or rejected directly (rejecting
    it needs an explanation); both steps are recorded."""
    try:
        result = review_svc.decide_commitment_review(
            session, workspace=ws, commitment_id=commitment_id, actor=human_actor(session, user.id),
            outcome=ReviewOutcome(body.outcome), expected_status=CommitmentStatus(body.expected_status),
            explanation=body.explanation)
    except svc.NotFound as exc:
        raise _not_found(exc) from None
    except TransitionRejected as exc:
        raise _rejected(exc) from None
    return CommitmentReviewDecisionOut(commitment=_out(result.commitment, ws),
                                       review_item=_review_item_out(session, result.review_item),
                                       decision_id=result.decision.id)
