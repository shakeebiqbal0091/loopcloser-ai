"""Who is calling. M2a has no real login yet; it uses a LOCAL-ONLY development
identity (ADR-024 #7) that is off by default and refuses to run outside local
development. Real authentication replaces this module's dev path later in M2.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from loopcloser.persistence.db import get_session
from loopcloser.persistence.models import User

dev_user_header = APIKeyHeader(
    name="X-Dev-User",
    auto_error=False,
    description="LOCAL DEVELOPMENT ONLY: the email of a seeded development user.",
)


def current_user(
    request: Request,
    dev_user: str | None = Depends(dev_user_header),
    session: Session = Depends(get_session),
) -> User:
    if not request.app.state.dev_identity_active:
        # Fail closed: without a configured authentication method nobody is let in.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            detail={"code": "not_authenticated",
                                    "message": "No authentication method is configured."})
    if not dev_user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            detail={"code": "not_authenticated",
                                    "message": "Send the X-Dev-User header (local development only)."})
    user = session.scalar(select(User).where(User.email == dev_user))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            detail={"code": "not_authenticated", "message": "Unknown development user."})
    return user
