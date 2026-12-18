"""FastAPI application factory. Run locally with:

    uv run uvicorn loopcloser.api.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from loopcloser.api.routes import router
from loopcloser.auth import build_signing_keys
from loopcloser.config import Settings, get_settings


DOCS_SCHEME = "Auth0"


def _docs_oauth(settings: Settings) -> dict[str, Any] | None:
    """Sign-in from the local API docs page: OAuth 2.0 authorization code with
    PKCE through Auth0's Google connection, for this API's audience. Public
    client: no client secret exists or is sent. No refresh token is requested
    (no `offline_access`). Swagger keeps the token in page memory only."""
    client_id = settings.auth_docs_client_id.strip()
    if not client_id:
        return None
    return {"clientId": client_id, "usePkceWithAuthorizationCodeGrant": True, "scopes": "openid",
            "additionalQueryStringParams": {"audience": settings.auth_audience,
                                            "connection": "google-oauth2"}}


def _add_docs_sign_in(app: FastAPI, issuer: str) -> None:
    """Describe Auth0 sign-in in the OpenAPI document, as an alternative way to
    supply the same bearer access token. It grants nothing by itself: every
    request is still validated by `current_user`."""
    base = issuer.rstrip("/")

    def openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, description=app.description,
                             routes=app.routes)
        schema.setdefault("components", {}).setdefault("securitySchemes", {})[DOCS_SCHEME] = {
            "type": "oauth2", "description": "Sign in with Google through Auth0 (local development).",
            "flows": {"authorizationCode": {"authorizationUrl": f"{base}/authorize",
                                            "tokenUrl": f"{base}/oauth/token",
                                            "scopes": {"openid": "Sign in"}}}}
        for operations in schema.get("paths", {}).values():
            for operation in operations.values():
                security = operation.get("security")
                if security and any("HTTPBearer" in requirement for requirement in security):
                    operation["security"] = [*security, {DOCS_SCHEME: ["openid"]}]
        app.openapi_schema = schema
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    docs_oauth = _docs_oauth(settings)
    app = FastAPI(
        title="LoopCloser AI — domain API",
        version="0.2.0 (M2 local development)",
        description="Local development build. Requests need an Auth0 access token for this API "
                    "(ADR-026, ADR-027).",
        swagger_ui_init_oauth=docs_oauth,
    )
    # Raises UnsafeConfiguration, so the app refuses to start, without an
    # HTTPS issuer and an audience (fail closed, ADR-027 #6).
    app.state.signing_keys = build_signing_keys(settings)
    app.state.auth_issuer = settings.auth_issuer
    app.state.auth_audience = settings.auth_audience
    app.include_router(router)
    if docs_oauth is not None:
        _add_docs_sign_in(app, settings.auth_issuer)

    @app.exception_handler(HTTPException)
    async def _error(_: Request, exc: HTTPException) -> JSONResponse:
        body = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
        return JSONResponse(status_code=exc.status_code, content={"error": body}, headers=exc.headers)

    return app


app = create_app()
