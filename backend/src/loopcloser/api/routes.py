"""HTTP endpoints. Every commitment route is nested under a workspace the
caller must belong to; workspace context is always explicit."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from loopcloser.api.identity import current_user
from loopcloser.api.schemas import (
    AuditEventOut,
    CommitmentCreate,
    CommitmentOut,
    DeadlineOut,
    ErrorOut,
    HistoryOut,
    TransitionIn,
    VersionOut,
    WorkspaceOut,
)
from loopcloser.domain.enums import DeadlineKind
from loopcloser.domain.transitions import RejectionCode, TransitionRejected
from loopcloser.persistence.db import get_session
from loopcloser.persistence.models import Commitment, User, Workspace
from loopcloser.services import commitments as svc
from loopcloser.services.accounts import human_actor

router = APIRouter()

REJECTION_STATUS = {
    RejectionCode.ACTOR_NOT_AUTHORIZED: status.HTTP_403_FORBIDDEN,
    RejectionCode.MISSING_REASON: status.HTTP_422_UNPROCESSABLE_CONTENT,
}
ERRORS = {401: {"model": ErrorOut}, 404: {"model": ErrorOut}}


def _not_found(exc: svc.NotFound) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "not_found", "message": str(exc)})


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
        overdue=svc.overdue(c, ws), current_version=c.current_version,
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
    Completing records your completion decision; reopening and archiving need a reason."""
    try:
        c = svc.apply_transition(session, workspace=ws, commitment_id=commitment_id,
                                 actor=human_actor(session, user.id), to_status=body.to_status,
                                 expected_status=body.expected_status, reason=body.reason)
    except svc.NotFound as exc:
        raise _not_found(exc) from None
    except TransitionRejected as exc:
        raise HTTPException(REJECTION_STATUS.get(exc.code, status.HTTP_409_CONFLICT),
                            detail={"code": exc.code.value, "message": exc.message}) from None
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
