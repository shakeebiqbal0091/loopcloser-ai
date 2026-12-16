"""Tables for the M2a walking skeleton (DOMAIN_MODEL 1.0.0 entities).

Workspace isolation is enforced in the database too: every workspace-scoped
child row carries workspace_id, and composite foreign keys make it impossible
to attach a version, review or decision to a commitment in another workspace.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: list[str]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


STATUSES = ["detected", "needs_review", "confirmed", "in_progress",
            "waiting_on_other", "completed", "cancelled", "archived"]


class Base(DeclarativeBase):
    pass


class User(Base):
    """Global: not owned by any workspace."""

    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    display_name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Actor(Base):
    """Who performed an action. A human Actor represents exactly one User;
    the Worker, scheduler and system Actors represent no User."""

    __tablename__ = "actors"
    __table_args__ = (
        CheckConstraint(_in("kind", ["human", "worker", "scheduler", "system"]), name="actor_kind"),
        CheckConstraint("(kind = 'human') = (user_id IS NOT NULL)", name="actor_human_has_user"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), unique=True)
    name: Mapped[str] = mapped_column(String(200))


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (
        CheckConstraint(_in("type", ["personal", "professional"]), name="workspace_type"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20))
    timezone: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkspaceMembership(Base):
    """The only path from a User to a workspace's data. Roles beyond 'owner'
    depend on open decision #2 and are not designed yet."""

    __tablename__ = "workspace_memberships"
    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id"),
        CheckConstraint(_in("role", ["owner"]), name="membership_role"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    role: Mapped[str] = mapped_column(String(20), default="owner")


class Commitment(Base):
    __tablename__ = "commitments"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="commitment_id_workspace"),
        CheckConstraint(_in("status", STATUSES), name="commitment_status"),
        CheckConstraint(_in("priority", ["low", "normal", "high", "urgent"]), name="commitment_priority"),
        CheckConstraint(_in("origin", ["manual", "source_derived"]), name="commitment_origin"),
        CheckConstraint(_in("deadline_kind", ["none", "date", "datetime"]), name="deadline_kind"),
        CheckConstraint(
            _in("deadline_basis", ["explicit", "user_confirmed", "inferred", "absent"]),
            name="deadline_basis",
        ),
        CheckConstraint(
            "(deadline_kind = 'none' AND deadline_date IS NULL AND deadline_at IS NULL)"
            " OR (deadline_kind = 'date' AND deadline_date IS NOT NULL AND deadline_at IS NULL)"
            " OR (deadline_kind = 'datetime' AND deadline_at IS NOT NULL AND deadline_date IS NULL"
            "     AND deadline_timezone IS NOT NULL)",
            name="deadline_shape",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    origin: Mapped[str] = mapped_column(String(20))
    deadline_kind: Mapped[str] = mapped_column(String(10), default="none")
    deadline_date: Mapped[date | None] = mapped_column(Date)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_timezone: Mapped[str | None] = mapped_column(String(64))
    deadline_text: Mapped[str | None] = mapped_column(String(300))
    deadline_basis: Mapped[str] = mapped_column(String(20), default="absent")
    current_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReviewItem(Base):
    """One entry in the shared review queue: exactly one type and one subject,
    in the same workspace. M2a uses it only for direct user completion."""

    __tablename__ = "review_items"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="review_item_id_workspace"),
        ForeignKeyConstraint(
            ["commitment_id", "workspace_id"], ["commitments.id", "commitments.workspace_id"]
        ),
        CheckConstraint(
            _in("review_type", ["candidate_review", "commitment_review", "duplicate_conflict",
                                "completion_confirmation", "workspace_transfer"]),
            name="review_type",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    review_type: Mapped[str] = mapped_column(String(30))
    commitment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    created_by_actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("actors.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReviewDecision(Base):
    """A human's answer to a Review Item. Immutable; supersession is explicit."""

    __tablename__ = "review_decisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["review_item_id", "workspace_id"], ["review_items.id", "review_items.workspace_id"]
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    review_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    outcome: Mapped[str] = mapped_column(String(40))
    decided_by_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("actors.id"))
    explanation: Mapped[str | None] = mapped_column(Text)
    supersedes_decision_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("review_decisions.id"), unique=True
    )
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CommitmentVersion(Base):
    """Immutable snapshot for every material change: actor, time, reason,
    previous and new status, and the decision it came from (if any)."""

    __tablename__ = "commitment_versions"
    __table_args__ = (
        UniqueConstraint("commitment_id", "version_number"),
        ForeignKeyConstraint(
            ["commitment_id", "workspace_id"], ["commitments.id", "commitments.workspace_id"]
        ),
        CheckConstraint(_in("status", STATUSES), name="version_status"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    commitment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    version_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))
    previous_status: Mapped[str | None] = mapped_column(String(20))
    change_code: Mapped[str] = mapped_column(String(10))  # N3, T5, T7, ...
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("actors.id"))
    reason: Mapped[str] = mapped_column(Text)
    review_decision_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("review_decisions.id"))
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    """Append-only record of a significant action. References records rather
    than copying their text. Workspace is null only for account-level events."""

    __tablename__ = "audit_events"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("workspaces.id"), index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("actors.id"))
    action: Mapped[str] = mapped_column(String(60))
    subject_type: Mapped[str] = mapped_column(String(40))
    subject_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), index=True)
    outcome: Mapped[str] = mapped_column(String(20))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
