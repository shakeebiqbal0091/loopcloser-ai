"""Users, their human Actor, their Personal and Professional workspaces, and
their sign-in identities (ADR-027).

Authentication never creates anything here. Users are provisioned, identities
linked and accounts disabled only by owner-run administration commands
(`loopcloser.admin`), never through an API endpoint, and never by email.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from loopcloser.auth import VerifiedIdentity
from loopcloser.domain.enums import ActorKind, WorkspaceType
from loopcloser.persistence.models import (
    Actor,
    AuditEvent,
    User,
    UserIdentity,
    Workspace,
    WorkspaceMembership,
)

#: Fixed ids of the non-human Actors created by migration 0001.
WORKER_ACTOR_ID = uuid.UUID("00000000-0000-0000-0000-00000000a001")
SCHEDULER_ACTOR_ID = uuid.UUID("00000000-0000-0000-0000-00000000a002")
SYSTEM_ACTOR_ID = uuid.UUID("00000000-0000-0000-0000-00000000a003")

#: Recorded on audit events from the owner-run commands: the command cannot
#: prove which person ran it, only that it ran with database access.
OWNER_RUN = "owner-run command"


class AccountError(Exception):
    """An account operation was refused. The message is safe to show."""


class NotProvisioned(AccountError):
    pass


class AccountDisabled(AccountError):
    pass


def human_actor(session: Session, user_id: uuid.UUID) -> Actor:
    actor = session.scalar(select(Actor).where(Actor.user_id == user_id))
    if actor is None:
        raise LookupError("User has no human Actor.")
    return actor


def _create_user_with_workspaces(session: Session, *, email: str, display_name: str,
                                 timezone_name: str) -> User:
    user = User(id=uuid.uuid4(), email=email, display_name=display_name)
    session.add(user)
    session.flush()
    session.add(Actor(kind=ActorKind.HUMAN.value, user_id=user.id, name=display_name))
    for ws_type, label in ((WorkspaceType.PERSONAL, "Personal"),
                           (WorkspaceType.PROFESSIONAL, "Professional")):
        ws = Workspace(id=uuid.uuid4(), name=f"{label} ({display_name})", type=ws_type.value,
                       timezone=timezone_name)
        session.add(ws)
        session.flush()
        session.add(WorkspaceMembership(workspace_id=ws.id, user_id=user.id, role="owner"))
    return user


def ensure_user_with_workspaces(session: Session, *, email: str, display_name: str,
                                timezone: str) -> User:
    """DEVELOPMENT SEEDING AND TESTS ONLY. Create (or return, found by email) a
    user with one human Actor and a Personal and a Professional workspace.

    Finding a User by email is acceptable only for local fake data. It is never
    used for sign-in or identity linking (ADR-027 #2, #4): use
    `provision_user` and `link_identity`.
    """
    user = session.scalar(select(User).where(User.email == email))
    if user is not None:
        return user
    user = _create_user_with_workspaces(session, email=email, display_name=display_name,
                                        timezone_name=timezone)
    session.commit()
    return user


def _audit_account(session: Session, *, action: str, user_id: uuid.UUID,
                   details: dict[str, Any]) -> None:
    session.add(AuditEvent(
        workspace_id=None, actor_id=SYSTEM_ACTOR_ID, action=action, subject_type="user",
        subject_id=user_id, outcome="succeeded", details={**details, "performed_by": OWNER_RUN}))


def _user(session: Session, user_id: uuid.UUID) -> User:
    user = session.get(User, user_id)
    if user is None:
        raise AccountError(f"No User with id {user_id}.")
    return user


def provision_user(session: Session, *, email: str, display_name: str, timezone_name: str) -> User:
    """Create a new User with a human Actor and owner memberships of a new
    Personal and Professional workspace (ADR-027 #2). Never reuses an existing
    User: an email already in use is refused, not linked."""
    if not email.strip() or not display_name.strip():
        raise AccountError("Email and display name are required.")
    if session.scalar(select(User.id).where(User.email == email)) is not None:
        raise AccountError("A User with this email already exists; nothing was created.")
    user = _create_user_with_workspaces(session, email=email, display_name=display_name,
                                        timezone_name=timezone_name)
    _audit_account(session, action="user_provisioned", user_id=user.id, details={})
    session.commit()
    return user


def active_identity(session: Session, user_id: uuid.UUID) -> UserIdentity | None:
    return session.scalar(select(UserIdentity).where(
        UserIdentity.user_id == user_id, UserIdentity.unlinked_at.is_(None)))


def link_identity(session: Session, *, user_id: uuid.UUID, identity: VerifiedIdentity) -> UserIdentity:
    """Link a verified sign-in identity to an existing User (ADR-027 #5).

    Refused if the identity was ever linked before (to anyone) or the User
    already has an active identity, so repeating a link cannot create a second
    one. Memberships, Actors and history are not touched.
    """
    user = _user(session, user_id)
    existing = session.scalar(select(UserIdentity).where(
        UserIdentity.issuer == identity.issuer, UserIdentity.subject == identity.subject))
    if existing is not None:
        raise AccountError("This sign-in identity is already linked (or was linked before); "
                           "nothing was changed.")
    if active_identity(session, user.id) is not None:
        raise AccountError("This User already has a linked sign-in identity; nothing was changed.")
    link = UserIdentity(id=uuid.uuid4(), user_id=user.id, issuer=identity.issuer,
                        subject=identity.subject)
    session.add(link)
    _audit_account(session, action="identity_linked", user_id=user.id, details={
        "identity_id": str(link.id), "issuer": identity.issuer, "subject": identity.subject})
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise AccountError("The link conflicts with an existing identity; nothing was changed.") from None
    return link


def unlink_identity(session: Session, *, user_id: uuid.UUID) -> UserIdentity:
    """End the User's active identity. The row is kept and can never be linked
    again (ADR-027 #4)."""
    link = active_identity(session, _user(session, user_id).id)
    if link is None:
        raise AccountError("This User has no linked sign-in identity; nothing was changed.")
    link.unlinked_at = datetime.now(timezone.utc)
    _audit_account(session, action="identity_unlinked", user_id=user_id, details={
        "identity_id": str(link.id), "issuer": link.issuer, "subject": link.subject})
    session.commit()
    return link


def set_user_disabled(session: Session, *, user_id: uuid.UUID, disabled: bool) -> User:
    """Disable or re-enable an account (ADR-027 #8). Takes effect on the next
    request; keeps the User's Actor, memberships and history."""
    user = _user(session, user_id)
    if disabled == (user.disabled_at is not None):
        raise AccountError(f"The account is already {'disabled' if disabled else 'enabled'}; "
                           "nothing was changed.")
    user.disabled_at = datetime.now(timezone.utc) if disabled else None
    _audit_account(session, action="user_disabled" if disabled else "user_enabled",
                   user_id=user.id, details={})
    session.commit()
    return user


def user_for_identity(session: Session, identity: VerifiedIdentity) -> User:
    """The provisioned, enabled User behind a verified identity, read from the
    database on every call (never cached). Never found by email."""
    user = session.scalar(
        select(User).join(UserIdentity, UserIdentity.user_id == User.id).where(
            UserIdentity.issuer == identity.issuer, UserIdentity.subject == identity.subject,
            UserIdentity.unlinked_at.is_(None)))
    if user is None:
        raise NotProvisioned("This sign-in is not linked to a LoopCloser account.")
    if user.disabled_at is not None:
        raise AccountDisabled("This account is disabled.")
    return user
