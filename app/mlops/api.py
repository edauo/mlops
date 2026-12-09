"""Read-only API for the current ML deployment status."""

import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "outputs" / "mlops" / "assessment.json"
router = APIRouter(prefix="/api/ml", tags=["Machine learning expérimental"])


class MLStatus(BaseModel):
    state: Literal["experimental_no_model", "assessment_not_run", "experimental_model_loaded"]
    model_available: bool
    decision: str
    message: str
    rows: int | None = None
    indicator_count: int | None = None
    max_periods_per_series: int | None = None
    recommendation: str | None = None
    model_version: str | None = None
    series_id: str | None = None
    frequency: str | None = None
    unit: str | None = None


@router.get("/status", response_model=MLStatus, summary="État expérimental du volet ML")
async def ml_status(request: Request):
    forecaster = getattr(request.app.state, "forecaster", None)
    if not REPORT.exists():
        return MLStatus(
            state="experimental_model_loaded" if forecaster else "assessment_not_run",
            model_available=forecaster is not None,
            decision="MODEL_PACKAGE_LOADED" if forecaster else "NOT_ASSESSED",
            message=("Un paquet approuvé est chargé; cette information ne remplace pas le rapport de performance."
                     if forecaster else "L'audit automatisé de faisabilité ML n'a pas encore été exécuté."),
            model_version=getattr(forecaster, "model_version", None),
            series_id=getattr(forecaster, "series_id", None),
            frequency=getattr(forecaster, "frequency", None),
            unit=getattr(forecaster, "unit", None),
        )
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    data = report["data"]
    return MLStatus(
        state="experimental_model_loaded" if forecaster else "experimental_no_model",
        model_available=forecaster is not None,
        decision="MODEL_PACKAGE_LOADED" if forecaster else report["decision"],
        message=("Un paquet approuvé est chargé; consultez son rapport de performance avant tout usage."
                 if forecaster else "Aucun paquet approuvé n'est chargé; aucune prévision n'est publiée."),
        rows=data["rows"], indicator_count=data["indicator_count"],
        max_periods_per_series=data["max_periods_per_series"], recommendation=report["recommendation"],
        model_version=getattr(forecaster, "model_version", None),
        series_id=getattr(forecaster, "series_id", None),
        frequency=getattr(forecaster, "frequency", None),
        unit=getattr(forecaster, "unit", None),
    )
