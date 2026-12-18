"""Access-token validation for human users (ADR-026, ADR-027 #7).

Shared by the REST API and the owner-run administration commands. It answers
only "which external identity signed in?"; whether that identity may do
anything is decided by LoopCloser from the database (ADR-027 #2, #8).

Tokens are never logged or included in error messages.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import jwt
from jwt import PyJWKClient

from loopcloser.config import Settings, jwks_url

ALGORITHM = "RS256"
REQUIRED_CLAIMS = ["exp", "iss", "aud", "sub"]
CLOCK_SKEW_SECONDS = 60
JWKS_CACHE_SECONDS = 600
JWKS_TIMEOUT_SECONDS = 5


class InvalidToken(Exception):
    """The token cannot be accepted. `reason` is a short category safe to log;
    it never contains the token."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class VerifiedIdentity:
    issuer: str
    subject: str
    issued_at: datetime | None = None


def build_signing_keys(settings: Settings) -> PyJWKClient:
    """The tenant's published signing keys (JWKS). Cached; an unknown key ID
    triggers at most one re-fetch, with PyJWT's cooldown against repeated
    fetches; redirects are not followed."""
    return PyJWKClient(jwks_url(settings), cache_jwk_set=True, lifespan=JWKS_CACHE_SECONDS,
                       timeout=JWKS_TIMEOUT_SECONDS)


class TokenVerifier:
    def __init__(self, *, issuer: str, audience: str, keys: PyJWKClient) -> None:
        self._issuer = issuer
        self._audience = audience
        self._keys = keys

    def verify(self, token: str) -> VerifiedIdentity:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError:
            raise InvalidToken("malformed") from None
        if header.get("alg") != ALGORITHM:
            raise InvalidToken("algorithm not allowed")
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid:
            raise InvalidToken("no key id")

        try:
            signing_key = self._keys.get_signing_key(kid)
        except jwt.PyJWKClientConnectionError:
            raise InvalidToken("signing keys unavailable") from None
        except (jwt.PyJWKClientError, jwt.PyJWKError, jwt.PyJWKSetError):
            raise InvalidToken("unknown signing key") from None
        if signing_key.key_type != "RSA":
            raise InvalidToken("signing key is not RSA")

        try:
            claims = jwt.decode(
                token, signing_key.key, algorithms=[ALGORITHM], audience=self._audience,
                issuer=self._issuer, leeway=CLOCK_SKEW_SECONDS, options={"require": REQUIRED_CLAIMS})
        except jwt.ExpiredSignatureError:
            raise InvalidToken("expired") from None
        except jwt.ImmatureSignatureError:
            raise InvalidToken("not yet valid") from None
        except jwt.InvalidAudienceError:
            raise InvalidToken("wrong audience") from None
        except jwt.InvalidIssuerError:
            raise InvalidToken("wrong issuer") from None
        except jwt.InvalidSignatureError:
            raise InvalidToken("bad signature") from None
        except jwt.PyJWTError:
            raise InvalidToken("invalid") from None

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            raise InvalidToken("no subject")
        # Machine (client-credentials) tokens never act as a human (ADR-027 #7).
        if claims.get("gty") == "client-credentials" or subject.endswith("@clients"):
            raise InvalidToken("machine token")

        iat = claims.get("iat")
        issued_at = (datetime.fromtimestamp(iat, timezone.utc)
                     if isinstance(iat, (int, float)) and not isinstance(iat, bool) else None)
        return VerifiedIdentity(issuer=self._issuer, subject=subject, issued_at=issued_at)
