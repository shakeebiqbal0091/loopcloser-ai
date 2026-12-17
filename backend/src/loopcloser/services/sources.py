"""Minimal Gmail connection, Source Item and Worker Run records (ADR-025 D1).

LOCAL PROVENANCE AND TEST RECORDS ONLY. Nothing here contacts Gmail, stores
credentials or tokens, synchronizes mail or runs the Worker. Real ingestion
arrives with M6 and the Worker with M4, each needing owner approval.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from loopcloser.domain.enums import WorkerCapability
from loopcloser.persistence.models import GmailConnection, SourceItem, Workspace, WorkerRun, utcnow


def create_gmail_connection(session: Session, *, workspace: Workspace, account_label: str) -> GmailConnection:
    conn = GmailConnection(id=uuid.uuid4(), workspace_id=workspace.id, account_label=account_label)
    session.add(conn)
    session.commit()
    return conn


def record_source_item(session: Session, *, connection: GmailConnection, provider_message_id: str,
                       source_timestamp: datetime | None = None,
                       availability: str = "available") -> SourceItem:
    """Record one email reference in its connection's workspace. The same
    provider message id is recorded once per connection."""
    existing = session.scalar(select(SourceItem).where(
        SourceItem.connection_id == connection.id,
        SourceItem.provider_message_id == provider_message_id))
    if existing is not None:
        return existing
    item = SourceItem(id=uuid.uuid4(), workspace_id=connection.workspace_id,
                      connection_id=connection.id, provider_message_id=provider_message_id,
                      source_timestamp=source_timestamp, availability=availability)
    session.add(item)
    session.commit()
    return item


def start_worker_run(session: Session, *, workspace: Workspace,
                     capability: WorkerCapability = WorkerCapability.COMMITMENT_CAPTURE,
                     trigger: str = "local_test", model_version: str | None = None,
                     prompt_version: str | None = None) -> WorkerRun:
    run = WorkerRun(id=uuid.uuid4(), workspace_id=workspace.id, capability=capability.value,
                    trigger=trigger, model_version=model_version, prompt_version=prompt_version)
    session.add(run)
    session.commit()
    return run


def finish_worker_run(session: Session, run: WorkerRun, outcome: str = "succeeded") -> WorkerRun:
    run.outcome = outcome
    run.finished_at = utcnow()
    session.commit()
    return run
