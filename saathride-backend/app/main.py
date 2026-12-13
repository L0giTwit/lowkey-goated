"""SaathRide FastAPI application entrypoint and AWS Lambda Mangum handler."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from mangum import Mangum

from app.api.v1 import (
    admin,
    auth,
    groups,
    matching,
    pickup_points,
    reports,
    term_break_board,
    travel_posts,
    trips,
    users,
)
from app.config import Settings, get_settings
from app.dependencies import build_container
from app.middleware.security import SecurityAndRateLimitMiddleware
from app.schemas.common import HealthResponse
from app.utils.exceptions import SaathRideError
from app.utils.logging import logger
from app.utils.security import utc_now_iso


def create_app(settings: Settings | None = None, table=None) -> FastAPI:  # type: ignore[no-untyped-def]
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):  # type: ignore[no-untyped-def]
        container = application.state.container
        if cfg.auto_seed_demo:
            existing = container.user_repo.list_by_university(cfg.default_university_id, limit=1)
            if not existing:
                from scripts.seed_data import seed_all

                seed_all(table=container.table, settings=cfg)
                logger.info("Auto-seeded initial SaathRide demonstration dataset.")
        yield

    application = FastAPI(
        title=f"{cfg.app_name} API",
        version=cfg.app_version,
        description=(
            "SaathRide — University-only shared ride coordination platform backend "
            "(AWS CodeQuest Track 3: Shared Ride). Same route. Shared journey."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    application.state.container = build_container(settings=cfg, table=table)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id"],
    )
    application.add_middleware(SecurityAndRateLimitMiddleware)

    @application.exception_handler(SaathRideError)
    async def saathride_exception_handler(
        request: Request, exc: SaathRideError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
                "request_id": request_id,
            },
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Unhandled server exception",
            extra={"request_id": request_id, "error_type": type(exc).__name__},
        )
        return JSONResponse(
            status_code=500,
            content={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected internal error occurred.",
                "request_id": request_id,
            },
        )

    @application.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check() -> HealthResponse:
        return HealthResponse(
            status="healthy",
            service=cfg.app_name,
            version=cfg.app_version,
            environment=cfg.environment,
            storage_backend=cfg.storage_backend,
            auth_mode=cfg.effective_auth_mode,
            timestamp=utc_now_iso(),
        )

    prefix = cfg.api_prefix
    application.include_router(auth.router, prefix=prefix)
    application.include_router(users.router, prefix=prefix)
    application.include_router(travel_posts.router, prefix=prefix)
    application.include_router(term_break_board.router, prefix=prefix)
    application.include_router(matching.router, prefix=prefix)
    application.include_router(groups.router, prefix=prefix)
    application.include_router(pickup_points.router, prefix=prefix)
    application.include_router(trips.router, prefix=prefix)
    application.include_router(reports.router, prefix=prefix)
    application.include_router(admin.router, prefix=prefix)

    # Serve saathride-frontend at "/" when present (local dev & single-service Render deploy)
    for candidate in (
        Path(__file__).resolve().parents[2] / "saathride-frontend",
        Path(__file__).resolve().parents[1] / "saathride-frontend",
    ):
        if candidate.is_dir():
            application.mount("/", StaticFiles(directory=str(candidate), html=True), name="frontend")
            break

    return application


app = create_app()
handler = Mangum(app, lifespan="off")
