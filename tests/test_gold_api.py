from contextlib import asynccontextmanager
from types import SimpleNamespace

from app import gold_api
from app.main import create_app


class FakeDB:
    calls = []
    async def fetch(self, query, *args):
        self.calls.append((query, args))
        if "GROUP BY domain ORDER BY domain" in query:
            return [{"domain": "CNSS", "observations": 152, "indicators": 3}]
        if "GROUP BY indicator_key" in query:
            return [{"indicator_key": "i1", "indicator": "Test", "domain": "CNSS", "observations": 1}]
        if "v_series_time" in query:
            return [{"fact_key": "f1", "unit": "MAD", "frequency": "annual"}]
        if "v_observation" in query and "ANY($3::text[])" in query:
            return [{"fact_key": "f1", "geography": "Nord", "unit": "MAD", "frequency": "annual",
                     "geography_scheme": "v1", "sector_scheme": None, "category_dimension": None,
                     "measure_type": "currency", "aggregation": "non_additive"}]
        if "SELECT DISTINCT domain" in query:
            return [{"domain": "CNSS", "resource_id": "r1", "sha256": "a" * 64}]
        return [{"fact_key": "f1", "domain": "CNSS", "unit": "MAD", "frequency": "annual",
                 "geography": "Nord", "sector": None, "category": None, "resource_id": "r1",
                 "source_row": 1}]

    async def fetchrow(self, query, *args):
        return {"tables": 123, "not_published": 123}


@asynccontextmanager
async def fake_connect(_request):
    yield FakeDB()


def resolve(coro):
    try:
        coro.send(None)
    except StopIteration as result:
        return result.value
    raise AssertionError("Fake Gold query unexpectedly suspended")


def exercise_gold_routes():
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=None)))
    api = create_app()
    assert {route.path for route in gold_api.router.routes} == {
        "/api/gold/domains", "/api/gold/indicators", "/api/gold/observations",
        "/api/gold/timeseries", "/api/gold/compare", "/api/gold/sources", "/api/gold/quality"}
    assert resolve(gold_api.domains(request))["items"]
    assert resolve(gold_api.indicators(request, limit=5))["items"]
    malicious = "x' OR 1=1--"
    assert resolve(gold_api.observations(request, indicator=malicious, limit=2))["items"]
    assert resolve(gold_api.timeseries(request, domain="CNSS", indicator="i1", geography="Nord"))["items"]
    compared = resolve(gold_api.compare(request, gold_api.CompareRequest(domain="CNSS", indicator="i1",
        dimension="geography", values=["Nord", "Sud"])))
    assert compared["compatible"] is True
    assert resolve(gold_api.sources(request))["items"]
    assert resolve(gold_api.quality(request))["silver_inventory"]["tables"] == 123
    assert any(malicious in args for _, args in FakeDB.calls)


def test_gold_read_routes_use_fixed_contract_and_bound_values(monkeypatch):
    monkeypatch.setattr(gold_api, "connect", fake_connect)
    exercise_gold_routes()
