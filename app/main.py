import asyncio
from contextlib import asynccontextmanager
import logging
import time
from pathlib import Path
from uuid import uuid4
from collections.abc import Awaitable, Callable

import asyncpg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.config import Settings
from app.assistant.api import router as assistant_router
from app.finance import router as finance_router
from app.gold_api import router as gold_router
from app.mlops.api import router as mlops_router
from app.mlops.inference import load_verified_forecaster, router as inference_router
from app.observatory import router as observatory_router

logger = logging.getLogger("uvicorn.error")


async def check_database(settings: Settings) -> None:
    connection = await asyncpg.connect(**settings.database_parameters(), timeout=2)
    try:
        await connection.fetchval("SELECT 1", timeout=2)
    finally:
        await connection.close(timeout=1)


def create_app(
    probe: Callable[[Settings], Awaitable[None]] = check_database,
) -> FastAPI:
    settings = Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        model_dir = Path(settings.ml_model_dir)
        if not model_dir.is_absolute():
            model_dir = Path(__file__).resolve().parents[1] / model_dir
        if model_dir.exists():
            try:
                application.state.forecaster = load_verified_forecaster(model_dir)
                logger.info("verified forecast model loaded from configured model directory")
            except Exception as error:
                logger.error("forecast model load failed type=%s", type(error).__name__)
        yield

    application = FastAPI(title="Beyond Numbers", version="0.2.0", lifespan=lifespan)
    application.state.settings = settings
    application.state.forecaster = None
    application.include_router(observatory_router)
    application.include_router(gold_router)
    application.include_router(finance_router)
    application.include_router(mlops_router)
    application.include_router(inference_router)
    application.include_router(assistant_router)

    @application.middleware("http")
    async def request_observability(request, call_next):
        request_id = uuid4().hex
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as error:
            logger.error("request failed id=%s method=%s path=%s error_type=%s",
                         request_id, request.method, request.url.path, type(error).__name__)
            raise
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        logger.info("request complete id=%s method=%s path=%s status=%d duration_ms=%.2f",
                    request_id, request.method, request.url.path, response.status_code, elapsed_ms)
        return response

    @application.get("/health")
    async def health() -> JSONResponse:
        try:
            await probe(settings)
        except (asyncpg.PostgresError, OSError, asyncio.TimeoutError) as error:
            logger.warning("PostgreSQL readiness failure (%s)", type(error).__name__)
            return JSONResponse(
                {"status": "degraded", "database": "unavailable"}, status_code=503
            )
        return JSONResponse({"status": "ok", "database": "ok"})

    return application


app = create_app()
