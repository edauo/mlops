from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_database_connection_profiles_keep_credentials_separate():
    settings = Settings(
        _env_file=None,
        db_user="mei_reader",
        db_password="reader-secret",
        db_reader_password="reader-secret",
        db_admin_user="mei_admin",
        db_admin_password="admin-secret",
        db_pipeline_user="mei_writer",
        db_pipeline_password="writer-secret",
    )
    assert settings.database_parameters()["user"] == "mei_reader"
    assert settings.admin_database_parameters()["user"] == "mei_admin"
    assert settings.admin_database_parameters()["password"] == "admin-secret"
    assert settings.pipeline_database_parameters()["user"] == "mei_writer"
    assert settings.pipeline_database_parameters()["password"] == "writer-secret"
    assert "reader-secret" not in repr(settings)
    assert "admin-secret" not in repr(settings)
    assert "writer-secret" not in repr(settings)


def test_runtime_reader_privileges_are_select_only_and_writer_has_no_delete():
    migration = (Path(__file__).resolve().parents[1] /
                 "infrastructure/migrations/003_least_privilege.sql").read_text(encoding="utf-8")
    reader_grants = [line for line in migration.splitlines()
                     if "TO mei_reader" in line or "mei_reader," in line]
    assert reader_grants
    assert all("SELECT" in line for line in reader_grants)
    assert "DELETE" not in migration.upper()
    assert "NOCREATEDB NOCREATEROLE" in (
        Path(__file__).resolve().parents[1] / "app/migrate.py"
    ).read_text(encoding="utf-8")


def test_health_response_has_request_id_and_does_not_leak_configuration():
    async def ready(_settings):
        return None

    app = create_app(probe=ready)
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID")
    assert response.json() == {"status": "ok", "database": "ok"}
