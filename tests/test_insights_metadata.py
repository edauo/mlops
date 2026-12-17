import pytest

from app.insights import metadata
from app.semantic import catalogue


@pytest.mark.parametrize("row, kind, direction", [
    ({"indicator": "Taux de chômage selon le diplôme et le milieu (Trimestriel)", "unit": "%", "measure_type": "rate"},
     "rate", "higher_is_worse"),
    ({"indicator": "Indice des prix à la consommation", "unit": "Indice", "measure_type": "index_or_count"},
     "index", "higher_is_worse"),
    ({"indicator": "Produit intérieur brut par secteur d'activité en volume aux prix de l'année précédente chaînés",
      "unit": "En millions de dhs", "measure_type": "index_or_count"}, "level", "higher_is_better"),
    ({"indicator": "Nombre des salariés déclarés**", "unit": "personnes", "measure_type": "count"},
     "level", "higher_is_better"),
    ({"indicator": "Rang Open Budget Index", "unit": "rang (classement source)", "measure_type": "rank"},
     "rank", "higher_is_worse"),
    ({"indicator": "Supervision par l'institution supérieure d'audit", "unit": "score (0–100)", "measure_type": "score"},
     "score", "higher_is_better"),
    ({"indicator": "Dépôts en devises", "unit": "MDH", "measure_type": "stock"}, "level", "neutral"),
    ({"indicator": "Créances sur les non résidents", "unit": "MDH", "measure_type": "stock"}, "level", "neutral"),
])
def test_inferred_metadata(row, kind, direction):
    found = metadata.indicator_metadata(row)
    assert (found["type"], found["direction"], found["origin"]) == (kind, direction, "inferred")


def test_contradictory_or_unknown_labels_stay_neutral():
    assert metadata.infer_direction("Montant") == "neutral"
    assert metadata.infer_direction("Dette et emploi") == "neutral"
    assert metadata.infer_direction(None) == "neutral"


def test_semantic_layer_wins_over_inference():
    overrides = metadata.semantic_overrides()
    spec = catalogue().series["chomage_national"]
    assert overrides[spec.indicator] == {"type": "rate", "direction": "higher_is_worse"}
    found = metadata.indicator_metadata({"indicator_key": spec.indicator, "indicator": "x", "unit": "MDH"}, overrides)
    assert found == {"type": "rate", "direction": "higher_is_worse", "origin": "semantic"}
    for value in overrides.values():
        assert value["type"] in metadata.KINDS and value["direction"] in metadata.DIRECTIONS


def test_gold_indicator_route_exposes_metadata(monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    from app import gold_api

    class DB:
        async def fetch(self, query, *args):
            return [{"indicator_key": "HCP_Inflation:x", "indicator": "Indice des prix à la consommation",
                     "unit": "Indice", "measure_type": "index_or_count"}]

    @asynccontextmanager
    async def connect(_request):
        yield DB()

    monkeypatch.setattr(gold_api, "connect", connect)
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=None)))
    item = asyncio.run(gold_api.indicators(request, domain=None, limit=5, offset=0))["items"][0]
    assert item["type"] == "index" and item["direction"] == "higher_is_worse" and item["origin"] == "inferred"
