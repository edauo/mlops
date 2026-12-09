"""Experimental, fail-closed forecasting API and trusted local model loader."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
from pathlib import Path
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.ml_contract import validate_calendar


class HistoryPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period_key: str = Field(min_length=4, max_length=10, pattern=r"^\d{4}(?:-\d{2}|Q[1-4])?$")
    value: float

    @field_validator("value")
    @classmethod
    def finite_value(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("value must be finite")
        return value


class ForecastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_id: str = Field(min_length=8, max_length=128)
    forecast_origin: str = Field(min_length=4, max_length=10)
    horizon: int = Field(ge=1, le=12)
    frequency: str = Field(pattern="^(monthly|quarterly|annual)$")
    unit: str = Field(min_length=1, max_length=80)
    history: list[HistoryPoint] = Field(min_length=2, max_length=240)
    model_version: str = Field(min_length=1, max_length=80)

    @field_validator("history")
    @classmethod
    def ordered_unique_history(cls, history: list[HistoryPoint]) -> list[HistoryPoint]:
        periods = [point.period_key for point in history]
        if periods != sorted(periods) or len(periods) != len(set(periods)):
            raise ValueError("history periods must be unique and in ascending order")
        return history

    @model_validator(mode="after")
    def validate_temporal_contract(self) -> "ForecastRequest":
        validate_calendar([point.period_key for point in self.history], self.frequency)
        validate_calendar([self.forecast_origin], self.frequency)
        if self.history[-1].period_key >= self.forecast_origin:
            raise ValueError("history must end strictly before forecast_origin")
        return self


class ForecastPoint(BaseModel):
    target_period: str
    prediction: float


class ForecastResponse(BaseModel):
    series_id: str
    forecast_origin: str
    horizon: int
    frequency: str
    unit: str
    model_version: str
    predictions: list[ForecastPoint]


class Forecaster(Protocol):
    model_version: str

    def forecast(self, history: list[HistoryPoint], horizon: int) -> list[float]: ...


router = APIRouter(prefix="/api/ml", tags=["Machine learning expérimental"])


def _require_api_key(request: Request, x_api_key: Annotated[str | None, Header()] = None) -> None:
    configured = request.app.state.settings.ml_api_key.get_secret_value()
    if not configured:
        raise HTTPException(status_code=503, detail="Inference API is not configured")
    if x_api_key is None or not hmac.compare_digest(configured, x_api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")


def next_period(origin: str, frequency: str, offset: int) -> str:
    if frequency == "monthly":
        year, month = map(int, origin.split("-"))
        month += offset
        year += (month - 1) // 12
        month = ((month - 1) % 12) + 1
        return f"{year:04d}-{month:02d}"
    if frequency == "quarterly":
        year, quarter = int(origin[:4]), int(origin[-1])
        quarter += offset
        year += (quarter - 1) // 4
        quarter = ((quarter - 1) % 4) + 1
        return f"{year:04d}Q{quarter}"
    if frequency == "annual":
        return str(int(origin[:4]) + offset)
    raise ValueError(f"Unsupported frequency: {frequency}")


@router.get("/ready", summary="Disponibilité du service de prévision")
def inference_ready(request: Request) -> dict[str, str]:
    if getattr(request.app.state, "forecaster", None) is None:
        raise HTTPException(status_code=503, detail="No verified model is loaded")
    if not request.app.state.settings.ml_api_key.get_secret_value():
        raise HTTPException(status_code=503, detail="Inference API is not configured")
    return {"status": "ready"}


@router.post("/forecast", response_model=ForecastResponse, summary="Prévision expérimentale authentifiée")
def forecast(
    payload: ForecastRequest,
    request: Request,
    _authenticated: Annotated[None, Depends(_require_api_key)],
) -> ForecastResponse:
    forecaster: Forecaster | None = getattr(request.app.state, "forecaster", None)
    if forecaster is None:
        raise HTTPException(status_code=503, detail="No verified model is loaded")
    if payload.model_version != forecaster.model_version:
        raise HTTPException(status_code=409, detail="Requested model version is unavailable")
    for field_name in ("series_id", "frequency", "unit"):
        expected = getattr(forecaster, field_name, None)
        if expected is not None and getattr(payload, field_name) != expected:
            raise HTTPException(status_code=409, detail=f"Request {field_name} does not match the loaded model")
    try:
        values = forecaster.forecast(payload.history, payload.horizon)
    except Exception as exc:
        # Do not expose model internals or request contents to API clients.
        raise HTTPException(status_code=500, detail="Forecast execution failed") from exc
    if len(values) != payload.horizon or any(not math.isfinite(float(value)) for value in values):
        raise HTTPException(status_code=500, detail="Model returned an invalid forecast")
    points = [
        ForecastPoint(target_period=next_period(payload.forecast_origin, payload.frequency, step),
                      prediction=float(value))
        for step, value in enumerate(values, start=1)
    ]
    return ForecastResponse(
        series_id=payload.series_id, forecast_origin=payload.forecast_origin,
        horizon=payload.horizon, frequency=payload.frequency, unit=payload.unit,
        model_version=forecaster.model_version, predictions=points,
    )


def load_verified_forecaster(model_dir: str | Path) -> Forecaster:
    """Load a DVC-managed trusted model package after checksum/signature checks.

    Joblib is pickle based: this function must only load artifacts from the project's
    verified DVC/package provenance, never an arbitrary user upload.
    """
    root = Path(model_dir)
    manifest_path, signature_path, model_path, example_path, card_path, environment_path = (
        root / "manifest.json", root / "signature.json", root / "model.joblib",
        root / "input_example.json", root / "model_card.md", root / "environment.txt",
    )
    for path in (manifest_path, signature_path, model_path, example_path, card_path, environment_path):
        if not path.is_file():
            raise FileNotFoundError(f"Incomplete model package: {path.name} is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    signature = json.loads(signature_path.read_text(encoding="utf-8"))
    provenance_fields = (
        "git_commit", "dvc_version", "dataset_sha256", "mlflow_run_id",
        "train_period_start", "train_period_end", "test_period_start", "test_period_end",
        "evaluation_report_sha256", "machine_id", "hyperparameters", "promotion_evidence",
    )
    missing_provenance = [
        name for name in provenance_fields if name not in manifest or manifest[name] in (None, "")
    ]
    if missing_provenance:
        raise ValueError(f"Model manifest is missing provenance fields: {', '.join(missing_provenance)}")
    if not isinstance(manifest["hyperparameters"], dict):
        raise ValueError("Model manifest hyperparameters must be an object")
    if manifest["train_period_end"] >= manifest["test_period_start"]:
        raise ValueError("Model manifest has overlapping train/test periods")
    if manifest.get("promotion_status") != "approved":
        raise ValueError("Model package is not approved for serving")
    expected = str(manifest.get("model_sha256", ""))
    actual = hashlib.sha256(model_path.read_bytes()).hexdigest()
    if not expected or not hmac.compare_digest(expected, actual):
        raise ValueError("Model artifact checksum mismatch")
    version = signature.get("model_version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("Model signature has no model_version")
    required_inputs = {"series_id", "forecast_origin", "horizon", "frequency", "unit", "history", "model_version"}
    if not required_inputs.issubset(set(signature.get("inputs", []))):
        raise ValueError("Model signature does not implement the forecast input contract")
    if "predictions" not in signature.get("outputs", []):
        raise ValueError("Model signature does not declare predictions output")
    for field_name in ("series_id", "frequency", "unit"):
        if not isinstance(signature.get(field_name), str) or not signature[field_name].strip():
            raise ValueError(f"Model signature has no {field_name}")
    example = json.loads(example_path.read_text(encoding="utf-8"))
    if not required_inputs.issubset(example):
        raise ValueError("Model input_example.json does not implement the forecast input contract")
    import joblib

    model = joblib.load(model_path)
    if not callable(getattr(model, "forecast", None)):
        raise TypeError("Loaded model must implement forecast(history, horizon)")
    model.model_version = version
    model.series_id = signature["series_id"]
    model.frequency = signature["frequency"]
    model.unit = signature["unit"]
    return model
