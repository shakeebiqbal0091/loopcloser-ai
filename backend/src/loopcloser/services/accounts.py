"""Users, their human Actor, and their Personal and Professional workspaces."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from loopcloser.domain.enums import ActorKind, WorkspaceType
from loopcloser.persistence.models import Actor, User, Workspace, WorkspaceMembership

#: Fixed ids of the non-human Actors created by migration 0001.
WORKER_ACTOR_ID = uuid.UUID("00000000-0000-0000-0000-00000000a001")
SCHEDULER_ACTOR_ID = uuid.UUID("00000000-0000-0000-0000-00000000a002")
SYSTEM_ACTOR_ID = uuid.UUID("00000000-0000-0000-0000-00000000a003")


def human_actor(session: Session, user_id: uuid.UUID) -> Actor:
    actor = session.scalar(select(Actor).where(Actor.user_id == user_id))
    if actor is None:
        raise LookupError("User has no human Actor.")
    return actor


def ensure_user_with_workspaces(session: Session, *, email: str, display_name: str,
                                timezone: str) -> User:
    """Create (or return) a user with one human Actor, a Personal workspace
    and a Professional workspace, each with an owner membership. Idempotent."""
    user = session.scalar(select(User).where(User.email == email))
    if user is not None:
        return user
    user = User(id=uuid.uuid4(), email=email, display_name=display_name)
    session.add(user)
    session.flush()
    session.add(Actor(kind=ActorKind.HUMAN.value, user_id=user.id, name=display_name))
    for ws_type, label in ((WorkspaceType.PERSONAL, "Personal"),
                           (WorkspaceType.PROFESSIONAL, "Professional")):
        ws = Workspace(id=uuid.uuid4(), name=f"{label} ({display_name})", type=ws_type.value,
                       timezone=timezone)
        session.add(ws)
        session.flush()
        session.add(WorkspaceMembership(workspace_id=ws.id, user_id=user.id, role="owner"))
    session.commit()
    return user
