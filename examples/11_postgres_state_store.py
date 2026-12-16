"""Durable state with PostgreSQL.

Set `REFRESH_ENGINE_POSTGRES_DSN` to a PostgreSQL connection string, for example
`postgresql://postgres:postgres@localhost:5432/postgres`, before running this
example. Use a test database and a role that can create a schema. Each run
creates a fresh schema for its state and drops that schema on exit.
"""

import asyncio
import os
import sys
from uuid import uuid4

from common import DictionarySource, Recorder
from postgres_store import PostgresStateStore
from psycopg import AsyncConnection, sql
from psycopg_pool import AsyncConnectionPool

from refresh_engine import (
    RefreshEngine,
    RefreshEngineConfig,
    RefreshRequest,
)


async def run_process(store: PostgresStateStore, contents: dict[str, int]) -> str:
    """Simulate one process lifetime: a fresh engine on the same database."""
    operation = Recorder()
    async with RefreshEngine(
        RefreshEngineConfig(
            source=DictionarySource(contents), operation=operation, store=store
        )
    ) as engine:
        result = await engine.refresh(RefreshRequest())
    return f"{result.status}, operations: {operation.take()}"


async def main() -> None:
    dsn = os.environ["REFRESH_ENGINE_POSTGRES_DSN"]
    schema = sql.Identifier(f"refresh_engine_demo_{uuid4().hex}")

    async def configure(connection: AsyncConnection) -> None:
        await connection.execute(sql.SQL("SET search_path TO {}").format(schema))
        await connection.commit()

    async with await AsyncConnection.connect(dsn, autocommit=True) as admin:
        await admin.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            async with AsyncConnectionPool(dsn, configure=configure) as pool:
                store = PostgresStateStore(pool)
                await store.create_schema()
                contents = {"alpha": 1, "beta": 1}
                print("first start:  ", await run_process(store, contents))
                print("restart:      ", await run_process(store, contents))
                print("after change: ", await run_process(store, {"alpha": 2}))
        finally:
            await admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(main())
