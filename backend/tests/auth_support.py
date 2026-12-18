"""TEST CODE ONLY: a test token issuer (ADR-027 #6).

Locally generated RSA keys sign tokens for a non-resolvable issuer
(`https://test-issuer.invalid/`). The application never loads these keys: the
tests replace only the signing-key source, through a FastAPI dependency
override, with a real `PyJWKClient` whose network fetch is answered from
memory. Token validation itself runs the production code path.
"""

from __future__ import annotations

import base64
import json
import time
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt import PyJWKClient
from jwt.algorithms import RSAAlgorithm

from loopcloser.auth import JWKS_CACHE_SECONDS, JWKS_TIMEOUT_SECONDS

TEST_ISSUER = "https://test-issuer.invalid/"
TEST_AUDIENCE = "https://rest-api.test.invalid"
MCP_AUDIENCE = "https://mcp.test.invalid"


def _new_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


#: Keys the test issuer may publish, by key id.
KEYS = {"k1": _new_key(), "k2": _new_key()}
#: A key that is never published (forged or unknown signatures).
OTHER_KEY = _new_key()


def public_jwk(kid: str) -> dict[str, Any]:
    jwk = json.loads(RSAAlgorithm.to_jwk(KEYS[kid].public_key()))
    jwk.update(kid=kid, use="sig", alg="RS256")
    return jwk


class FakeJwksEndpoint:
    """What the issuer's JWKS URL would return; counts fetches."""

    def __init__(self) -> None:
        self.published = ["k1"]
        self.fetches = 0
        self.fail = False

    def document(self) -> dict[str, Any]:
        self.fetches += 1
        if self.fail:
            raise jwt.PyJWKClientConnectionError("simulated JWKS outage")
        return {"keys": [public_jwk(kid) for kid in self.published]}


class InMemoryJwksClient(PyJWKClient):
    """The production key client (same cache, refresh and cooldown logic),
    with only the network fetch replaced."""

    def __init__(self, endpoint: FakeJwksEndpoint) -> None:
        super().__init__(TEST_ISSUER + ".well-known/jwks.json", cache_jwk_set=True,
                         lifespan=JWKS_CACHE_SECONDS, timeout=JWKS_TIMEOUT_SECONDS)
        self.endpoint = endpoint

    def fetch_data(self) -> Any:
        data = self.endpoint.document()
        self._last_successful_fetch = time.monotonic()
        return data

    def let_cache_expire(self) -> None:
        """Simulate the cached key list (10 minutes) having expired."""
        cached = self.jwk_set_cache.jwk_set_with_timestamp if self.jwk_set_cache else None
        if cached is not None:
            cached.timestamp -= self.jwk_set_cache.lifespan + 1

    def let_cooldown_pass(self) -> None:
        """Simulate the refresh cooldown (30 s) having elapsed."""
        if self._last_successful_fetch is not None:
            self._last_successful_fetch -= self.cooldown_duration + 1


def mint(subject: str | None = "google-oauth2|alice", *, kid: str | None = "k1", key: Any = None,
         algorithm: str = "RS256", drop: tuple[str, ...] = (), **claims: Any) -> str:
    """A signed access token. By default valid for the test REST API audience."""
    now = int(time.time())
    payload: dict[str, Any] = {"iss": TEST_ISSUER, "aud": [TEST_AUDIENCE, TEST_ISSUER + "userinfo"],
                               "sub": subject, "iat": now, "exp": now + 3600, "scope": "openid profile"}
    payload.update(claims)
    for name in drop:
        payload.pop(name, None)
    headers = {"kid": kid} if kid else {}
    return jwt.encode(payload, key if key is not None else KEYS[kid or "k1"], algorithm=algorithm,
                      headers=headers)


def unsigned_token(**claims: Any) -> str:
    """An `alg: none` token, which must always be refused."""
    def part(obj: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()
    now = int(time.time())
    payload = {"iss": TEST_ISSUER, "aud": TEST_AUDIENCE, "sub": "google-oauth2|alice",
               "iat": now, "exp": now + 3600, **claims}
    return f"{part({'alg': 'none', 'kid': 'k1', 'typ': 'JWT'})}.{part(payload)}."


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
