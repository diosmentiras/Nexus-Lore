"""One request, one transaction. Configure SQLite like the PostgreSQL deployment."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings


def create_engine(url: str, **options):
    database = make_url(url)
    if database.get_backend_name() == "sqlite" and database.database not in (None, "", ":memory:"):
        Path(database.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_async_engine(database, echo=settings.debug, hide_parameters=True, **options)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine.sync_engine, "connect")
        def set_pragmas(connection, _):
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.close()

    return engine


engine = create_engine(settings.database_url)
async_session = async_sessionmaker(engine, expire_on_commit=False)


async def get_db():
    async with async_session.begin() as db:
        yield db


# The transaction must commit before FastAPI sends a success response.
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]


async def begin_snapshot(db: AsyncSession):
    """Keep the six table reads in one database snapshot even under concurrent edits.

    Called before the first query of a read-only transfer request. SQLite's legacy
    transaction mode otherwise does not start a read transaction for SELECT.
    """
    if db.get_bind().dialect.name == "postgresql":
        await db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    else:
        connection = await db.connection()
        raw = await connection.get_raw_connection()
        if not raw.driver_connection.in_transaction:
            await connection.exec_driver_sql("BEGIN")


async def lock_world(db: AsyncSession, world_id: str):
    """Serialize data migrations with other writes on the same workspace."""
    from sqlalchemy import select, text

    from app.models import World

    if db.get_bind().dialect.name == "sqlite":
        # A no-op UPDATE requests the reserved write lock before calculating the snapshot.
        await db.execute(text("UPDATE worlds SET id=id WHERE 0"))
    return await db.scalar(
        select(World).filter_by(id=world_id).with_for_update().execution_options(populate_existing=True)
    )
