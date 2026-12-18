"""Who is calling (ADR-026, ADR-027). Every protected request must carry an
Auth0 access token for the REST API; the token only identifies the external
sign-in. LoopCloser then decides, from the database on every request, whether
that identity is a provisioned, enabled User. Workspace membership is checked
separately for each workspace route (`routes.workspace_for`).

There is no other way in: the former local development identity (X-Dev-User)
has been removed (ADR-024 #7).
"""

from __future__ import annotations

import logging

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy.orm import Session

from loopcloser.auth import InvalidToken, TokenVerifier
from loopcloser.persistence.db import get_session
from loopcloser.persistence.models import User
from loopcloser.services import accounts

log = logging.getLogger("loopcloser.auth")

bearer = HTTPBearer(auto_error=False, description="An Auth0 access token for the LoopCloser REST API.")


def signing_keys(request: Request) -> PyJWKClient:
    """The Auth0 tenant's signing keys, created at startup from settings."""
    return request.app.state.signing_keys


def _unauthenticated() -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED,
                         detail={"code": "not_authenticated", "message": "A valid access token is required."},
                         headers={"WWW-Authenticate": "Bearer"})


def current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    keys: PyJWKClient = Depends(signing_keys),
    session: Session = Depends(get_session),
) -> User:
    if credentials is None:
        raise _unauthenticated()
    verifier = TokenVerifier(issuer=request.app.state.auth_issuer,
                             audience=request.app.state.auth_audience, keys=keys)
    try:
        identity = verifier.verify(credentials.credentials)
    except InvalidToken as exc:
        log.info("Access token rejected: %s", exc.reason)  # never the token itself
        raise _unauthenticated() from None
    try:
        return accounts.user_for_identity(session, identity)
    except accounts.NotProvisioned as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            detail={"code": "account_not_provisioned", "message": str(exc)}) from None
    except accounts.AccountDisabled as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            detail={"code": "account_disabled", "message": str(exc)}) from None
