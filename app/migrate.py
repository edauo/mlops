import asyncio
import hashlib
import re
from pathlib import Path

import asyncpg

from app.config import Settings


async def provision_runtime_roles(connection: asyncpg.Connection, settings: Settings) -> None:
    admin_role = settings.db_admin_user or settings.db_user
    roles = (
        ("mei_reader", settings.reader_role_password()),
        ("mei_writer", settings.db_pipeline_password.get_secret_value() or settings.db_password.get_secret_value()),
    )
    for role, password in roles:
        if role == admin_role:
            continue
        if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", role) or not password:
            raise RuntimeError("A non-empty password and a valid runtime role are required.")
        exists = await connection.fetchval("SELECT 1 FROM pg_roles WHERE rolname=$1", role)
        command = await connection.fetchval(
            "SELECT format('%s %I WITH LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT', $1::text, $2::text, $3::text)",
            "ALTER ROLE" if exists else "CREATE ROLE", role, password,
        )
        await connection.execute(command)


async def migrate() -> None:
    root = Path(__file__).resolve().parents[1] / "infrastructure" / "migrations"
    migrations = sorted(root.glob("*.sql"))
    if not migrations:
        raise RuntimeError("No SQL migrations found")
    settings = Settings()
    connection = await asyncpg.connect(**settings.admin_database_parameters(), timeout=5)
    try:
        await provision_runtime_roles(connection, settings)
        async with connection.transaction():
            await connection.execute("SELECT pg_advisory_xact_lock(617113)")
            await connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migration "
                "(name text PRIMARY KEY, sha256 text NOT NULL, "
                "applied_at timestamptz NOT NULL DEFAULT now())"
            )
            for migration in migrations:
                contents = migration.read_bytes()
                fingerprint = hashlib.sha256(contents).hexdigest()
                previous = await connection.fetchval(
                    "SELECT sha256 FROM schema_migration WHERE name=$1", migration.name
                )
                if previous == fingerprint:
                    continue
                if previous is not None and migration.name != "004_gold.sql":
                    raise RuntimeError(f"Applied migration has changed: {migration.name}")
                if previous is not None and migration.name == "004_gold.sql":
                    # 004 creates only the isolated Gold schema; re-apply it transactionally
                    # so unreleased Gold DDL fixes can be installed without touching app schemas.
                    await connection.execute("DROP SCHEMA IF EXISTS gold CASCADE")
                await connection.execute(contents.decode("utf-8"))
                if previous is None:
                    await connection.execute(
                        "INSERT INTO schema_migration (name, sha256) VALUES ($1, $2)",
                        migration.name,
                        fingerprint,
                    )
                else:
                    await connection.execute("UPDATE schema_migration SET sha256=$2 WHERE name=$1",
                                             migration.name, fingerprint)
            admin_role = settings.db_admin_user or settings.db_user
            default_privileges = (
                "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT SELECT ON TABLES TO mei_reader",
                "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT SELECT, INSERT, UPDATE, REFERENCES ON TABLES TO mei_writer",
                "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO mei_writer",
            )
            for template in default_privileges:
                command = await connection.fetchval("SELECT format($1::text, $2::text)", template, admin_role)
                await connection.execute(command)
    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(migrate())
