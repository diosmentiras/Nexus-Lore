"""Real ASGI requests against a disposable database. Never touches the user's DB."""

import os
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.session import create_engine, get_db
from app.main import app
from app.models import Base
from app.services.world_service import ensure_default_world


class ApiTest(unittest.IsolatedAsyncioTestCase):
    file_backed = False

    async def asyncSetUp(self):
        pg_url = os.environ.get("NEXUS_TEST_POSTGRES")
        if pg_url:
            self.schema = "nexus_test_" + uuid4().hex
            self.engine = create_engine(pg_url, connect_args={"server_settings": {"search_path": self.schema}})
        elif self.file_backed:
            folder = tempfile.TemporaryDirectory(prefix="nexus-sql-")
            self.addCleanup(folder.cleanup)
            self.engine = create_engine(f"sqlite+aiosqlite:///{Path(folder.name).as_posix()}/test.db")
        else:
            self.engine = create_engine("sqlite+aiosqlite:///:memory:")
        self.addAsyncCleanup(self.cleanup_db)
        async with self.engine.begin() as conn:
            if pg_url:
                await conn.execute(text(f"CREATE SCHEMA {self.schema}"))
            await conn.run_sync(Base.metadata.create_all)
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

        async def test_db():
            async with self.sessions.begin() as db:
                yield db

        app.dependency_overrides[get_db] = test_db
        async with self.sessions.begin() as db:
            self.world = (await ensure_default_world(db)).id
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/")
        self.addAsyncCleanup(self.client.aclose)

    async def cleanup_db(self):
        app.dependency_overrides.pop(get_db, None)
        if hasattr(self, "schema"):
            async with self.engine.begin() as conn:
                await conn.execute(text(f"DROP SCHEMA IF EXISTS {self.schema} CASCADE"))
        await self.engine.dispose()

    async def post(self, endpoint: str, **body) -> dict:
        response = await self.client.post(endpoint, json=body)
        self.assertTrue(response.is_success, response.text[:1200])
        return response.json()

    async def get(self, endpoint: str, **params):
        response = await self.client.get(endpoint, params=params)
        self.assertTrue(response.is_success, response.text[:1200])
        return response.json()

    async def add_world(self, slug="sea") -> str:
        return (await self.post("worlds", name="潮汐", slug=slug))["id"]

    async def add_person(self, name="黎明", **fields) -> str:
        fields.setdefault("world_id", self.world)
        fields.setdefault("entity_type", "character")
        return (await self.post("entities", name=name, **fields))["id"]
