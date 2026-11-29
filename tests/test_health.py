import json

import pytest
from fastapi.routing import APIRoute

from app.config import Settings
from app.main import create_app


def call_health(probe):
    route = next(
        route
        for route in create_app(probe).routes
        if isinstance(route, APIRoute) and route.path == "/health"
    )
    with pytest.raises(StopIteration) as result:
        route.endpoint().send(None)
    return result.value.value


def test_health_probe_success():
    async def available(settings: Settings) -> None:
        assert settings.db_port > 0

    response = call_health(available)
    assert response.status_code == 200
    assert json.loads(response.body) == {"status": "ok", "database": "ok"}


def test_health_probe_degraded():
    async def unavailable(_settings: Settings) -> None:
        raise OSError("secret must not escape into response")

    response = call_health(unavailable)
    assert response.status_code == 503
    assert json.loads(response.body) == {"status": "degraded", "database": "unavailable"}


def test_settings_environment(monkeypatch):
    monkeypatch.setenv("MEI_DB_PORT", "55433")
    monkeypatch.setenv("MEI_DB_PASSWORD", "synthetic-test-secret")
    settings = Settings(_env_file=None)
    assert settings.db_port == 55433
    assert "synthetic-test-secret" not in repr(settings)
