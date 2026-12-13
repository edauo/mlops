"""Small standalone model-serving application (no database or assistant imports)."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.config import Settings
from app.mlops.api import router as experimental_router
from app.mlops.inference import load_verified_forecaster, router


logger = logging.getLogger("uvicorn.error")
settings = Settings()


@asynccontextmanager
async def lifespan(application: FastAPI):
    model_dir = Path(settings.ml_model_dir)
    if not model_dir.is_absolute():
        model_dir = Path(__file__).resolve().parents[2] / model_dir
    if model_dir.exists():
        try:
            application.state.forecaster = load_verified_forecaster(model_dir)
            logger.info("verified forecast model loaded")
        except Exception as error:
            logger.error("forecast model load failed type=%s", type(error).__name__)
    yield


app = FastAPI(title="Beyond Numbers - ML inference", version="0.1.0", lifespan=lifespan)
app.state.settings = settings
app.state.forecaster = None
app.include_router(router)
app.include_router(experimental_router)


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    return {"status": "ok"}
