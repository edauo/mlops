"""Read-only API for the current ML deployment status."""

import json
from pathlib import Path
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel


ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "outputs" / "mlops" / "assessment.json"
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
