"""FastAPI application factory. Run locally with:

    uv run uvicorn loopcloser.api.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from loopcloser.api.routes import router
from loopcloser.config import Settings, dev_identity_active, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="LoopCloser AI — domain API",
        version="0.1.0 (M2a local walking skeleton)",
        description="Local development build. Authentication is a LOCAL-ONLY development identity.",
    )
    # Raises UnsafeConfiguration, so the app refuses to start, if the
    # development identity is enabled anywhere it must not be.
    app.state.dev_identity_active = dev_identity_active(settings)
    app.include_router(router)

    @app.exception_handler(HTTPException)
    async def _error(_: Request, exc: HTTPException) -> JSONResponse:
        body = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
        return JSONResponse(status_code=exc.status_code, content={"error": body})

    return app


app = create_app()
