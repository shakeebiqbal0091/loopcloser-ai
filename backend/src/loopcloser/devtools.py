"""Local development helpers.

    uv run python -m loopcloser.devtools seed

creates the development user `dev-user@loopcloser.local` with a Personal and a
Professional workspace.

    uv run python -m loopcloser.devtools demo-review

adds clearly labelled FAKE review data to that user's Personal workspace: a
local Gmail connection record (no credentials, no Gmail access), two source
items and one Worker Run, then records, as the Worker actor, one automatically
captured commitment (`detected`) and one Candidate awaiting review. Nothing
contacts Gmail or any AI model.

Both refuse to run outside a local development or test environment with a
database on this computer. The seeded user cannot sign in until the owner
links a real Auth0 identity to it (`python -m loopcloser.admin link-identity`,
ADR-027 #5); there is no development login.
"""

from __future__ import annotations

import sys
import uuid

from loopcloser.config import UnsafeConfiguration, get_settings, require_local_development
from loopcloser.persistence.db import get_engine, make_session_factory
from loopcloser.domain.enums import MandatoryReviewFlag
from loopcloser.persistence.models import Actor
from loopcloser.services import sources
from loopcloser.services.accounts import WORKER_ACTOR_ID, ensure_user_with_workspaces
from loopcloser.services.capture import ExtractionResult, record_extraction
from loopcloser.services.commitments import workspaces_for_user

DEV_USER_EMAIL = "dev-user@loopcloser.local"


def seed() -> None:
    settings = get_settings()
    try:
        require_local_development(settings, "seed")
    except UnsafeConfiguration as exc:
        sys.exit(str(exc))
    session = make_session_factory(get_engine())()
    try:
        user = ensure_user_with_workspaces(session, email=DEV_USER_EMAIL,
                                           display_name="Dev User", timezone=settings.dev_timezone)
        print(f"Development user: {user.email}  (User id {user.id})")
        for ws in workspaces_for_user(session, user.id):
            print(f"  {ws.type:<13} workspace {ws.id}  (timezone {ws.timezone})")
    finally:
        session.close()


def demo_review() -> None:
    settings = get_settings()
    try:
        require_local_development(settings, "add demo data")
    except UnsafeConfiguration as exc:
        sys.exit(str(exc))
    session = make_session_factory(get_engine())()
    try:
        user = ensure_user_with_workspaces(session, email=DEV_USER_EMAIL,
                                           display_name="Dev User", timezone=settings.dev_timezone)
        ws = next(w for w in workspaces_for_user(session, user.id) if w.type == "personal")
        conn = sources.create_gmail_connection(session, workspace=ws,
                                               account_label="demo (fake, no Gmail access)")
        run = sources.start_worker_run(session, workspace=ws, trigger="local_demo")
        worker = session.get(Actor, WORKER_ACTOR_ID)
        tag = uuid.uuid4().hex[:8]
        captured = record_extraction(session, workspace=ws, actor=worker, result=ExtractionResult(
            source_item_id=sources.record_source_item(
                session, connection=conn, provider_message_id=f"demo-{tag}-1").id,
            worker_run_id=run.id, title="[demo] Send the signed contract to Sam", confidence=0.96))
        candidate = record_extraction(session, workspace=ws, actor=worker, result=ExtractionResult(
            source_item_id=sources.record_source_item(
                session, connection=conn, provider_message_id=f"demo-{tag}-2").id,
            worker_run_id=run.id, title="[demo] Maybe review the budget", confidence=0.62,
            deadline_text="sometime next week",
            flags=frozenset({MandatoryReviewFlag.AMBIGUOUS_DEADLINE})))
        sources.finish_worker_run(session, run)
        print(f"Personal workspace {ws.id}")
        print(f"  detected commitment {captured.commitment.id}")  # type: ignore[union-attr]
        print(f"  candidate           {candidate.candidate.id}")  # type: ignore[union-attr]
    finally:
        session.close()


COMMANDS = {"seed": seed, "demo-review": demo_review}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        sys.exit("usage: python -m loopcloser.devtools seed | demo-review")
    COMMANDS[sys.argv[1]]()
