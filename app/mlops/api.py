"""Read-only API for the current ML deployment status."""

import json
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "outputs" / "mlops" / "assessment.json"
BENCHMARK_REPORT = Path(__file__).with_name("unemployment_benchmark.json")
router = APIRouter(prefix="/api/ml", tags=["Machine learning expérimental"])


class MLStatus(BaseModel):
    state: Literal["experimental_no_model", "assessment_not_run"]
    model_available: bool
    decision: str
    message: str
    rows: int | None = None
    indicator_count: int | None = None
    max_periods_per_series: int | None = None
    recommendation: str | None = None


@router.get("/status", response_model=MLStatus, summary="État expérimental du volet ML")
async def ml_status():
    if not REPORT.exists():
        return MLStatus(
            state="assessment_not_run", model_available=False, decision="NOT_ASSESSED",
            message="L'audit automatisé de faisabilité ML n'a pas encore été exécuté.",
        )
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    data = report["data"]
    return MLStatus(
        state="experimental_no_model", model_available=False, decision=report["decision"],
        message="Aucun modèle candidat n'a été validé; aucune prévision n'est publiée.",
        rows=data["rows"], indicator_count=data["indicator_count"],
        max_periods_per_series=data["max_periods_per_series"], recommendation=report["recommendation"],
    )


@router.get("/chomage/benchmark", summary="Benchmark expérimental du taux de chômage")
def unemployment_benchmark():
    if not BENCHMARK_REPORT.exists():
        raise HTTPException(status_code=503, detail="Benchmark chômage indisponible.")
    try:
        return json.loads(BENCHMARK_REPORT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=503, detail="Benchmark chômage illisible.") from error


class UnemploymentPredictionInput(BaseModel):
    observed_quarter: date = Field(examples=["2025-10-01"])
    observed_rate_pct: float = Field(ge=0, le=100, allow_inf_nan=False, examples=[13.0])

    @field_validator("observed_quarter")
    @classmethod
    def validate_quarter(cls, value: date) -> date:
        if value.day != 1 or value.month not in (1, 4, 7, 10):
            raise ValueError("Expected the first day of a calendar quarter")
        if not date(2006, 1, 1) <= value <= date.today() or value.year == 9999:
            raise ValueError("Expected an observed quarter within the supported calendar")
        return value


class UnemploymentPrediction(BaseModel):
    forecast_quarter: date
    forecast_rate_pct: float
    model: Literal["naive_last_observation"] = "naive_last_observation"
    experimental: Literal[True] = True
    benchmark_dataset_sha256: str
    benchmark_mlflow_run_id: str


@router.post("/chomage/predict", response_model=UnemploymentPrediction)
def predict_unemployment(payload: UnemploymentPredictionInput) -> UnemploymentPrediction:
    """Forecast the next national quarter from the supplied observed rate."""
    quarter = payload.observed_quarter
    year, month = divmod(quarter.month + 2, 12)
    return UnemploymentPrediction(
        forecast_quarter=date(quarter.year + year, month + 1, 1),
        forecast_rate_pct=payload.observed_rate_pct,
        benchmark_dataset_sha256="027079ea1fcc6905211ea9a23f0d4f5cb3d40af898ee2a590cc78e96afded171",
        benchmark_mlflow_run_id="baf728a37a2a4167a274dceac33c9eb3",
    )
