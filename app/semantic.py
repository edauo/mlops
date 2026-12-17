"""Couche sémantique : catalogue des secteurs et séries nommées (semantic/*.yaml).

Les fichiers YAML sont de la configuration versionnée ; ils sont validés au chargement
pour qu'une coquille (série inconnue, type invalide) échoue tôt, dans les tests.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parents[1] / "semantic"
Kind = Literal["rate", "level", "index", "score", "rank"]
Direction = Literal["higher_is_better", "higher_is_worse", "neutral"]


class SeriesSpec(BaseModel):
    id: str
    label: str
    short: str
    domain: str
    indicator: str
    filters: dict[Literal["geography", "sector", "category"], str] = Field(default_factory=dict)
    unit: str | None = None
    type: Kind
    direction: Direction
    source: str


class CutSpec(BaseModel):
    id: str
    label: str
    domain: str
    dimension: Literal["category", "geography", "sector", "indicator"]
    indicator: str | None = None
    pattern_indicator: str | None = None
    pattern: str | None = None
    exclude: list[str] = Field(default_factory=list)
    strip: str | None = None
    national: str | None = None
    unit: str | None = None
    type: Kind
    direction: Direction
    source: str

    @model_validator(mode="after")
    def check_target(self):
        if self.dimension == "indicator":
            if not self.pattern_indicator:
                raise ValueError(f"{self.id}: une coupe par indicateur exige pattern_indicator")
        elif not self.indicator:
            raise ValueError(f"{self.id}: indicator est obligatoire")
        return self

    def clean_label(self, label: str) -> str:
        label = label.replace(self.strip, "") if self.strip else label
        return " ".join(label.split())


class SectorSpec(BaseModel):
    id: str
    label: str
    question: str
    gold_domains: list[str] = Field(default_factory=list)
    headline: str | None = None
    kpis: list[str] = Field(default_factory=list)
    breakdown: str | None = None
    ranking: str | None = None
    caveats: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)

    @property
    def planned(self) -> bool:
        """Aucun domaine Gold : le secteur est en préparation quelle que soit la base."""
        return not self.gold_domains or not self.headline


class Catalogue(BaseModel):
    series: dict[str, SeriesSpec]
    cuts: dict[str, CutSpec]
    sectors: list[SectorSpec]

    @model_validator(mode="after")
    def check_references(self):
        ids = [sector.id for sector in self.sectors]
        if len(ids) != len(set(ids)):
            raise ValueError("identifiants de secteur dupliqués")
        for sector in self.sectors:
            for series in ([sector.headline] if sector.headline else []) + sector.kpis:
                if series not in self.series:
                    raise ValueError(f"{sector.id}: série inconnue {series}")
                if self.series[series].domain not in sector.gold_domains:
                    raise ValueError(f"{sector.id}: {series} n'appartient à aucun domaine déclaré")
            for cut in (sector.breakdown, sector.ranking):
                if cut and cut not in self.cuts:
                    raise ValueError(f"{sector.id}: coupe inconnue {cut}")
            if sector.headline and sector.kpis and sector.kpis[0] != sector.headline:
                raise ValueError(f"{sector.id}: la première carte doit être la série principale")
        for cut in self.cuts.values():
            if cut.national and cut.national not in self.series:
                raise ValueError(f"{cut.id}: série nationale inconnue {cut.national}")
        return self

    def sector(self, sector_id: str) -> SectorSpec | None:
        return next((sector for sector in self.sectors if sector.id == sector_id), None)


def _read(name: str) -> dict:
    return yaml.safe_load((ROOT / name).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def catalogue() -> Catalogue:
    indicators, sectors = _read("indicators.yaml"), _read("sectors.yaml")
    return Catalogue(
        series={key: SeriesSpec(id=key, **value) for key, value in indicators["series"].items()},
        cuts={key: CutSpec(id=key, **value) for key, value in indicators["cuts"].items()},
        sectors=[SectorSpec(**item) for item in sectors["sectors"]],
    )
