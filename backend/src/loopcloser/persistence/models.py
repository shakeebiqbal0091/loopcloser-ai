"""Tables for M2a and M2b (DOMAIN_MODEL 1.0.0 entities; ADR-024, ADR-025).

Workspace isolation is enforced in the database too: every workspace-scoped
child row carries workspace_id, and composite foreign keys make it impossible
to attach a version, review or decision to a commitment in another workspace.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Double,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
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
    # Set while the account is disabled (ADR-027 #8): every request is refused,
    # but the User, Actor, memberships and history are kept. Reversible.
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserIdentity(Base):
    """An external sign-in identity (token issuer + subject) linked to one User
    (ADR-027 #4). Never matched by email. Rows are never deleted: unlinking sets
    `unlinked_at` once, and a database trigger refuses any other change."""

    __tablename__ = "user_identities"
    __table_args__ = (
        UniqueConstraint("issuer", "subject", name="identity_issuer_subject"),
        CheckConstraint("issuer <> '' AND subject <> ''", name="identity_not_blank"),
        CheckConstraint("unlinked_at IS NULL OR unlinked_at >= linked_at",
                        name="identity_unlinked_after_linked"),
        Index("one_active_identity_per_user", "user_id", unique=True,
              postgresql_where=text("unlinked_at IS NULL")),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    issuer: Mapped[str] = mapped_column(String(500))
    subject: Mapped[str] = mapped_column(String(255))
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    unlinked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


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
        CheckConstraint("extraction_confidence BETWEEN 0 AND 1", name="commitment_confidence_range"),
        ForeignKeyConstraint(["worker_run_id", "workspace_id"],
                             ["worker_runs.id", "worker_runs.workspace_id"]),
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
    #: Set for source-derived commitments (N1, N4); never for manual ones.
    extraction_confidence: Mapped[float | None] = mapped_column(Double)
    worker_run_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    current_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReviewItem(Base):
    """One entry in the shared review queue: exactly one type and one subject,
    in the same workspace (DOMAIN_MODEL §4.5).

    is_open is derived from the item's current decision (open while it has no
    decision or its current decision is *defer*). It is maintained only by the
    review_decisions trigger so the database can enforce "at most one open
    commitment review per commitment" (ADR-025 D2)."""

    __tablename__ = "review_items"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="review_item_id_workspace"),
        ForeignKeyConstraint(
            ["commitment_id", "workspace_id"], ["commitments.id", "commitments.workspace_id"]
        ),
        ForeignKeyConstraint(
            ["candidate_id", "workspace_id"],
            ["commitment_candidates.id", "commitment_candidates.workspace_id"],
        ),
        CheckConstraint(
            _in("review_type", ["candidate_review", "commitment_review", "duplicate_conflict",
                                "completion_confirmation", "workspace_transfer"]),
            name="review_type",
        ),
        # Exactly one subject, of the kind its review type requires. Review
        # types whose subjects are not built yet cannot be created at all.
        CheckConstraint(
            "(review_type IN ('commitment_review', 'completion_confirmation')"
            "  AND commitment_id IS NOT NULL AND candidate_id IS NULL)"
            " OR (review_type = 'candidate_review'"
            "  AND candidate_id IS NOT NULL AND commitment_id IS NULL)",
            name="review_subject_matches_type",
        ),
        Index("one_open_commitment_review", "commitment_id", unique=True,
              postgresql_where=text("is_open AND review_type = 'commitment_review'")),
        Index("one_candidate_review_per_candidate", "candidate_id", unique=True,
              postgresql_where=text("review_type = 'candidate_review'")),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    review_type: Mapped[str] = mapped_column(String(30))
    commitment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    candidate_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_by_actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("actors.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReviewDecision(Base):
    """A human's answer to a Review Item. Immutable; supersession is explicit."""

    __tablename__ = "review_decisions"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="review_decision_id_workspace"),
        ForeignKeyConstraint(
            ["review_item_id", "workspace_id"], ["review_items.id", "review_items.workspace_id"]
        ),
        CheckConstraint(
            _in("outcome", ["promote", "not_a_commitment", "confirm", "reject_or_cancel",
                            "confirm_completion", "reject_insufficient_evidence", "defer"]),
            name="review_outcome",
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
        # The decision a version came from must be in the version's workspace
        # (migration 0003). A null reference is not checked.
        ForeignKeyConstraint(
            ["review_decision_id", "workspace_id"],
            ["review_decisions.id", "review_decisions.workspace_id"],
            name="commitment_versions_review_decision_fkey",
        ),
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
    review_decision_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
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


class GmailConnection(Base):
    """A Gmail connection record owned by exactly one workspace (ADR-013).
    M2b: a local provenance and test record only (ADR-025 D1). It holds no
    credentials or tokens and grants no Gmail access."""

    __tablename__ = "gmail_connections"
    __table_args__ = (UniqueConstraint("id", "workspace_id", name="gmail_connection_id_workspace"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    account_label: Mapped[str] = mapped_column(String(320))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SourceItem(Base):
    """One imported email, identified by the provider's message id (untrusted
    data). Belongs to its connection's workspace."""

    __tablename__ = "source_items"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="source_item_id_workspace"),
        UniqueConstraint("connection_id", "provider_message_id", name="source_item_provider_id"),
        ForeignKeyConstraint(["connection_id", "workspace_id"],
                             ["gmail_connections.id", "gmail_connections.workspace_id"]),
        CheckConstraint(_in("provider", ["gmail"]), name="source_item_provider"),
        CheckConstraint(_in("availability", ["available", "unavailable"]), name="source_item_availability"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    provider: Mapped[str] = mapped_column(String(20), default="gmail")
    provider_message_id: Mapped[str] = mapped_column(String(500))
    source_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    availability: Mapped[str] = mapped_column(String(20), default="available")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorkerRun(Base):
    """One execution of one Worker capability in one workspace (Question I).
    M2b: a provenance record only; no Worker runs yet (ADR-025 D1)."""

    __tablename__ = "worker_runs"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="worker_run_id_workspace"),
        CheckConstraint(
            _in("capability", ["commitment_capture", "commitment_monitoring",
                               "followup_preparation", "completion_verification"]),
            name="worker_run_capability",
        ),
        CheckConstraint(
            _in("outcome", ["running", "succeeded", "failed", "interrupted", "partially_completed"]),
            name="worker_run_outcome",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    capability: Mapped[str] = mapped_column(String(40))
    trigger: Mapped[str] = mapped_column(String(40))
    model_version: Mapped[str | None] = mapped_column(String(100))
    prompt_version: Mapped[str | None] = mapped_column(String(100))
    outcome: Mapped[str] = mapped_column(String(30), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CommitmentCandidate(Base):
    """A possible commitment extracted from a source by the Worker. Not a
    commitment and has no lifecycle status (DOMAIN_MODEL §4.4, §5.4).
    Promoted at most once; never edited or deleted otherwise (trigger)."""

    __tablename__ = "commitment_candidates"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id", name="candidate_id_workspace"),
        ForeignKeyConstraint(["source_item_id", "workspace_id"],
                             ["source_items.id", "source_items.workspace_id"]),
        ForeignKeyConstraint(["worker_run_id", "workspace_id"],
                             ["worker_runs.id", "worker_runs.workspace_id"]),
        ForeignKeyConstraint(["promoted_commitment_id", "workspace_id"],
                             ["commitments.id", "commitments.workspace_id"]),
        CheckConstraint(_in("priority", ["low", "normal", "high", "urgent"]), name="candidate_priority"),
        CheckConstraint(_in("deadline_kind", ["none", "date", "datetime"]), name="candidate_deadline_kind"),
        CheckConstraint(
            _in("deadline_basis", ["explicit", "user_confirmed", "inferred", "absent"]),
            name="candidate_deadline_basis",
        ),
        CheckConstraint(
            "(deadline_kind = 'none' AND deadline_date IS NULL AND deadline_at IS NULL)"
            " OR (deadline_kind = 'date' AND deadline_date IS NOT NULL AND deadline_at IS NULL)"
            " OR (deadline_kind = 'datetime' AND deadline_at IS NOT NULL AND deadline_date IS NULL"
            "     AND deadline_timezone IS NOT NULL)",
            name="candidate_deadline_shape",
        ),
        CheckConstraint("extraction_confidence BETWEEN 0 AND 1", name="candidate_confidence_range"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    source_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    worker_run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    title: Mapped[str | None] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    deadline_kind: Mapped[str] = mapped_column(String(10), default="none")
    deadline_date: Mapped[date | None] = mapped_column(Date)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_timezone: Mapped[str | None] = mapped_column(String(64))
    deadline_text: Mapped[str | None] = mapped_column(String(300))
    deadline_basis: Mapped[str] = mapped_column(String(20), default="absent")
    #: Null when the Worker's score was missing or invalid (see uncertainty).
    extraction_confidence: Mapped[float | None] = mapped_column(Double)
    #: Mandatory-review flags, routing reasons and any invalid raw score.
    uncertainty: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    promoted_commitment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CommitmentSourceLink(Base):
    """Connects a commitment to a source item in the same workspace, with its
    purpose (DOMAIN_MODEL §4.4). Append-only."""

    __tablename__ = "commitment_source_links"
    __table_args__ = (
        UniqueConstraint("commitment_id", "source_item_id", "purpose", name="commitment_source_link_unique"),
        ForeignKeyConstraint(["commitment_id", "workspace_id"],
                             ["commitments.id", "commitments.workspace_id"]),
        ForeignKeyConstraint(["source_item_id", "workspace_id"],
                             ["source_items.id", "source_items.workspace_id"]),
        CheckConstraint(_in("purpose", ["provenance", "context"]), name="source_link_purpose"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id"), index=True)
    commitment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    source_item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    purpose: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
