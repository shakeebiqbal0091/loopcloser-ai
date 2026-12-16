"""Local development helpers.

    uv run python -m loopcloser.devtools seed

creates the development user `dev-user@loopcloser.local` with a Personal and a
Professional workspace. Refuses to run unless the local development identity
is active (development or test environment, local database).
"""

from __future__ import annotations

import sys

from loopcloser.config import dev_identity_active, get_settings
from loopcloser.persistence.db import get_engine, make_session_factory
from loopcloser.services.accounts import ensure_user_with_workspaces
from loopcloser.services.commitments import workspaces_for_user

DEV_USER_EMAIL = "dev-user@loopcloser.local"


def seed() -> None:
    settings = get_settings()
    if not dev_identity_active(settings):
        sys.exit("Refusing to seed: the local development identity is not enabled.")
    session = make_session_factory(get_engine())()
    try:
        user = ensure_user_with_workspaces(session, email=DEV_USER_EMAIL,
                                           display_name="Dev User", timezone=settings.dev_timezone)
        print(f"Development user: {user.email}")
        for ws in workspaces_for_user(session, user.id):
            print(f"  {ws.type:<13} workspace {ws.id}  (timezone {ws.timezone})")
    finally:
        session.close()


if __name__ == "__main__":
    if sys.argv[1:] != ["seed"]:
        sys.exit("usage: python -m loopcloser.devtools seed")
    seed()
