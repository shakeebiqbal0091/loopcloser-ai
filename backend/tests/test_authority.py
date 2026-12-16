"""Human-only authority enforced in the shared service, not just the API:
non-human Actors cannot decide a status, and denied attempts are audited."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from loopcloser.domain.enums import CommitmentStatus as S
from loopcloser.domain.transitions import RejectionCode, TransitionRejected
from loopcloser.persistence.models import Actor, AuditEvent, Commitment, CommitmentVersion
from loopcloser.services.accounts import (
    SCHEDULER_ACTOR_ID,
    SYSTEM_ACTOR_ID,
    WORKER_ACTOR_ID,
    human_actor,
)
from loopcloser.services.commitments import NewCommitment, apply_transition, create_manual_commitment


@pytest.fixture
def commitment(session, alice):
    return create_manual_commitment(session, workspace=alice.personal,
                                    actor=human_actor(session, alice.user.id),
                                    data=NewCommitment(title="Reply to the landlord"))


@pytest.mark.parametrize("actor_id", [WORKER_ACTOR_ID, SCHEDULER_ACTOR_ID, SYSTEM_ACTOR_ID])
@pytest.mark.parametrize("target", [S.IN_PROGRESS, S.COMPLETED, S.CANCELLED])
def test_non_human_actors_cannot_change_status_and_are_audited(session, alice, commitment, actor_id, target):
    actor = session.get(Actor, actor_id)
    with pytest.raises(TransitionRejected) as exc:
        apply_transition(session, workspace=alice.personal, commitment_id=commitment.id, actor=actor,
                         to_status=target, expected_status=S.CONFIRMED, reason=None)
    assert exc.value.code == RejectionCode.ACTOR_NOT_AUTHORIZED

    session.expire_all()
    assert session.get(Commitment, commitment.id).status == "confirmed"
    versions = session.scalars(select(CommitmentVersion).where(
        CommitmentVersion.commitment_id == commitment.id)).all()
    assert len(versions) == 1
    denied = session.scalars(select(AuditEvent).where(AuditEvent.action == "denied_operation")).all()
    assert len(denied) == 1
    assert denied[0].actor_id == actor_id
    assert denied[0].outcome == "denied"


def test_non_human_actors_cannot_create_manual_commitments(session, alice):
    with pytest.raises(TransitionRejected):
        create_manual_commitment(session, workspace=alice.personal,
                                 actor=session.get(Actor, WORKER_ACTOR_ID),
                                 data=NewCommitment(title="Invented by the Worker"))


@pytest.mark.parametrize("table", ["audit_events", "commitment_versions"])
def test_history_tables_are_append_only(session, commitment, table):
    for statement in (f"UPDATE {table} SET workspace_id = workspace_id", f"DELETE FROM {table}"):
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(text(statement))
        session.rollback()


def test_non_human_actors_exist_and_represent_no_user(session, alice):
    for actor_id in (WORKER_ACTOR_ID, SCHEDULER_ACTOR_ID, SYSTEM_ACTOR_ID):
        actor = session.get(Actor, actor_id)
        assert actor is not None and actor.user_id is None
    # The database refuses a non-human Actor that claims to represent a User.
    session.add(Actor(id=uuid.uuid4(), kind="worker", user_id=alice.user.id, name="Impostor"))
    with pytest.raises(IntegrityError, match="actor_human_has_user"):
        session.flush()
    session.rollback()
