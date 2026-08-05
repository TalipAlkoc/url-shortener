import os

os.environ["DATABASE_URL"] = "postgresql+asyncpg://postgres:postgres@localhost:5432/url_shortener_test"
os.environ["REDIS_URL"] = "redis://localhost:6379/1"

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from url_shortener.db.redis import redis_client
from url_shortener.db.session import Base, engine
from url_shortener.main import app


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await redis_client.flushdb()
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await redis_client.flushdb()
    await engine.dispose()
    await redis_client.connection_pool.disconnect()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
