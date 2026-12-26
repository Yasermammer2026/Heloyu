"""PostgreSQL integration: connectivity, transactional isolation and migrations."""

import pytest
from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

import heloyu.models  # noqa: F401  (registers every model on Base.metadata)
from heloyu.infrastructure.db import Base
from tests.support.reset_db import API_ROOT

pytestmark = [pytest.mark.integration, pytest.mark.covers("infrastructure")]


async def test_connected_to_isolated_test_database(db_session: AsyncSession) -> None:
    name = (await db_session.execute(text("SELECT current_database()"))).scalar_one()
    assert name.endswith("_test")


async def test_writes_in_a_test_are_rolled_back(engine: AsyncEngine, db_session: AsyncSession) -> None:
    await db_session.execute(text("CREATE TABLE scratch_rollback_probe (id int)"))
    await db_session.execute(text("INSERT INTO scratch_rollback_probe VALUES (1), (2)"))
    count = (await db_session.execute(text("SELECT count(*) FROM scratch_rollback_probe"))).scalar_one()
    assert count == 2

    # A separate connection must not see the uncommitted table.
    async with engine.connect() as other:
        visible = await other.run_sync(lambda sync: inspect(sync).has_table("scratch_rollback_probe"))
    assert visible is False


def test_migrations_upgrade_to_head_and_match_models() -> None:
    config = Config(str(API_ROOT / "alembic.ini"))
    command.upgrade(config, "head")
    heads = set(ScriptDirectory.from_config(config).get_heads())

    import asyncio

    from sqlalchemy.ext.asyncio import create_async_engine

    from heloyu.core.config import get_settings

    def inspect_db(connection: Connection) -> tuple[set[str], list[object]]:
        from alembic.autogenerate import compare_metadata

        context = MigrationContext.configure(connection)
        return set(context.get_current_heads()), compare_metadata(context, Base.metadata)

    async def run() -> tuple[set[str], list[object]]:
        engine = create_async_engine(str(get_settings().database_url))
        try:
            async with engine.connect() as connection:
                return await connection.run_sync(inspect_db)
        finally:
            await engine.dispose()

    current, diff = asyncio.run(run())
    assert current == heads, "database is not at the migration head"
    assert diff == [], f"models and migrations differ; add an Alembic revision: {diff}"
