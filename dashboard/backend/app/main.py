from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .config import Settings, get_settings
from .deps import DbSession, require_user
from .gates import GateClosedError
from .routers import auth, meta, model, plans, potential, rankings, segments


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.is_sqlite:
        from .seed import bootstrap_sqlite

        bootstrap_sqlite()
    if settings.bootstrap_admin_email and settings.bootstrap_admin_password:
        from .db import get_session_factory
        from .seed import ensure_bootstrap_admin

        session = get_session_factory()()
        try:
            ensure_bootstrap_admin(session)
        finally:
            session.close()
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="TAPI Dashboard API",
        description="Backend serving the dashboard frontend.",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
            # A browser only reads a response header if CORS exposes it. Without this the
            # frontend cannot see the X-Total-Count the overview needs to detect truncation.
            expose_headers=["X-Total-Count"],
        )

    @app.exception_handler(GateClosedError)
    async def gate_closed_handler(_: Request, exc: GateClosedError) -> JSONResponse:
        """Refusal for the layers that raise on a closed release gate.

        ``/plans`` never raises: it answers 200 with ``available: false`` and the same gate
        object, so its state and its reason arrive together.
        """
        return JSONResponse(
            status_code=409,
            content={
                "detail": "layer is gated",
                "gate": exc.status.as_dict(),
            },
        )

    @app.get("/health", tags=["meta"])
    def health(db: DbSession) -> dict[str, object]:
        payload: dict[str, object] = {
            "environment": settings.environment,
            "mode": settings.dashboard_mode,
            "uploads": settings.uploads_enabled,
        }
        try:
            db.execute(text("select 1"))
        except SQLAlchemyError:
            return {"status": "degraded", **payload}
        return {"status": "ok", **payload}

    # Login/logout/me stay public; every data router requires an active session. The dependency
    # is applied at inclusion so a route cannot be added to one of them without a session.
    app.include_router(auth.router)
    protected = [Depends(require_user)]
    app.include_router(meta.router, dependencies=protected)
    app.include_router(potential.router, dependencies=protected)
    app.include_router(rankings.router, dependencies=protected)
    app.include_router(plans.router, dependencies=protected)
    app.include_router(segments.router, dependencies=protected)
    app.include_router(model.router, dependencies=protected)

    if settings.uploads_enabled:
        from .routers import datasets

        app.include_router(datasets.router)
    else:

        @app.post("/datasets", tags=["datasets"], status_code=503)
        def uploads_disabled() -> JSONResponse:
            """The public deployment does not ship the scoring stack, so uploads are refused.

            A 503 (not a 404) keeps the endpoint discoverable and tells a client the capability is
            intentionally off here; the upload runs locally or through the ``upload_month.py`` CLI.
            """
            return JSONResponse(
                status_code=503,
                content={
                    "detail": "upload is disabled in this deployment",
                    "reason": "the public deployment does not ship the scoring stack",
                },
            )

    return app


app = create_app()
