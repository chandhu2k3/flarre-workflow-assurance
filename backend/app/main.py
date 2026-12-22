from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .api import audit as audit_api
from .api import events as events_api
from .api import findings as findings_api
from .api import system as system_api
from .api import workflows as workflows_api
from .config import BACKEND_DIR, PROJECT_DIR, get_settings
from .database import SessionLocal
from .errors import ApiError
from .seed import seed_database

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("app")
request_logger = logging.getLogger("app.request")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s v%s (env=%s)", settings.app_name, settings.app_version, settings.app_env)
    logger.info(
        "Semantic evaluator: configured_mode=%s llm_configured=%s model=%s",
        settings.semantic_evaluator_mode,
        settings.llm_configured,
        settings.llm_model,
    )
    try:
        with SessionLocal() as db:
            seed_database(db, settings)
        logger.info("Demo tenant seed verified")
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Database initialization failed. Run 'alembic upgrade head' and check DATABASE_URL. Details: %s", exc
        )
    yield
    logger.info("Shutting down")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Outcome assurance for multi-agent P&C claims workflows. Controlled demo mode uses a shared "
        "X-Demo-Token header. All simulated claims, documents, and payouts are synthetic."
    ),
    lifespan=lifespan,
)

cors_origins = settings.cors_origin_list or ["http://localhost:5173"]
# The demo token is intentionally shipped to the browser, so a wildcard is acceptable for a public synthetic demo.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if "*" in cors_origins else cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Demo-Token", "X-Tenant-Id", "X-Reviewer-Id"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if request.url.path not in {"/health"}:
        request_logger.info(
            "%s %s -> %s (%sms)", request.method, request.url.path, response.status_code, elapsed_ms
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _error(status_code: int, code: str, message: str, **extra) -> JSONResponse:
    detail = {"code": code, "message": message}
    if extra:
        detail.update(extra)
    return JSONResponse(status_code=status_code, content={"detail": detail})


@app.exception_handler(ApiError)
async def api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
    return _error(exc.status_code, exc.code, exc.message, **({"details": exc.details} if exc.details else {}))


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    errors = []
    for error in exc.errors():
        errors.append(
            {
                "loc": [str(part) for part in error.get("loc", [])],
                "msg": str(error.get("msg", "Invalid value")),
                "type": str(error.get("type", "validation_error")),
            }
        )
    return _error(422, "validation_error", "Request validation failed.", errors=errors)


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return _error(500, "internal_error", "An unexpected error occurred. No state change was committed.")


@app.get("/health", tags=["system"])
def health():
    database = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        logger.error("Health check database failure: %s", exc)
        database = "unavailable"
    status = "ok" if database == "ok" else "degraded"
    return {
        "status": status,
        "database": database,
        "service": settings.app_name,
        "version": settings.app_version,
        "semantic_evaluator_mode": settings.semantic_evaluator_mode,
        "llm_configured": settings.llm_configured,
    }


API_PREFIX = "/api/v1"
for router in (system_api.router, events_api.router, workflows_api.router, findings_api.router, audit_api.router):
    app.include_router(router, prefix=API_PREFIX)

FRONTEND_DIST = PROJECT_DIR / "frontend" / "dist"
if (FRONTEND_DIST / "index.html").exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
    root_files = {
        path.name: path
        for path in FRONTEND_DIST.iterdir()
        if path.is_file() and path.name != "index.html"
    }

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json", "health")):
            return _error(404, "not_found", "Resource not found.")
        candidate = root_files.get(full_path)
        if candidate is not None:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
else:

    @app.get("/", include_in_schema=False)
    def root():
        return {
            "name": settings.app_name,
            "version": settings.app_version,
            "status": "api",
            "message": "This is the Flarre Workflow Assurance API. The web console is deployed separately.",
            "web_console": settings.web_console_url,
            "docs": "/docs",
            "health": "/health",
            "api_base": API_PREFIX,
        }
