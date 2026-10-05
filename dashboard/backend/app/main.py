from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .config import get_settings
from .deps import DbSession
from .gates import GateClosedError
from .routers import datasets, meta, model, plans, potential, rankings, segments


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.is_sqlite:
        from .seed import bootstrap_sqlite

        bootstrap_sqlite()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="TAPI Dashboard API",
        description="Backend serving the dashboard frontend.",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["*"],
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
    def health(db: DbSession) -> dict[str, str]:
        try:
            db.execute(text("select 1"))
        except SQLAlchemyError:
            return {"status": "degraded", "environment": settings.environment}
        return {"status": "ok", "environment": settings.environment}

    app.include_router(meta.router)
    app.include_router(potential.router)
    app.include_router(rankings.router)
    app.include_router(plans.router)
    app.include_router(segments.router)
    app.include_router(model.router)
    app.include_router(datasets.router)
    return app


app = create_app()
