"""Tests for database session and connection management."""

import asyncio
import importlib
import os

import pytest

from app.db import session as db_session_module


def test_database_session_generators_close_sessions(monkeypatch):
    """Test that database session generators properly close sessions."""
    class FakeSyncSession:
        closed = False

        def close(self):
            self.closed = True

    sync_session = FakeSyncSession()
    monkeypatch.setattr(
        db_session_module,
        "SessionLocal",
        lambda: sync_session,
    )
    sync_generator = db_session_module.get_db()
    assert next(sync_generator) is sync_session
    sync_generator.close()
    assert sync_session.closed is True

    class FakeAsyncContext:
        closed = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            self.closed = True

    async_context = FakeAsyncContext()
    monkeypatch.setattr(
        db_session_module,
        "AsyncSessionLocal",
        lambda: async_context,
    )

    async def consume_async_session():
        generator = db_session_module.get_async_db()
        assert await anext(generator) is async_context
        await generator.aclose()

    asyncio.run(consume_async_session())
    assert async_context.closed is True


def test_database_session_derives_supported_async_drivers():
    """Test database session derives supported async drivers from DATABASE_URL."""
    database_url = os.environ.get("DATABASE_URL")
    async_database_url = os.environ.get("ASYNC_DATABASE_URL")
    initial_engine = db_session_module.engine
    initial_async_engine = db_session_module.async_engine
    derived_engines = []
    derived_async_engines = []
    try:
        os.environ["DATABASE_URL"] = "sqlite:///./coverage-session.db"
        os.environ["ASYNC_DATABASE_URL"] = ""
        module = importlib.reload(db_session_module)
        derived_engines.append(module.engine)
        derived_async_engines.append(module.async_engine)
        assert module.ASYNC_DATABASE_URL == "sqlite+aiosqlite:///./coverage-session.db"

        os.environ["DATABASE_URL"] = (
            "postgresql+psycopg://localhost/shopping"
        )
        os.environ["ASYNC_DATABASE_URL"] = ""
        module = importlib.reload(db_session_module)
        derived_engines.append(module.engine)
        derived_async_engines.append(module.async_engine)
        assert module.ASYNC_DATABASE_URL == (
            "postgresql+asyncpg://localhost/shopping"
        )

        os.environ["DATABASE_URL"] = "oracle://localhost/db"
        os.environ["ASYNC_DATABASE_URL"] = ""
        with pytest.raises(ValueError, match="Unsupported DATABASE_URL scheme"):
            importlib.reload(db_session_module)
    finally:
        os.environ["DATABASE_URL"] = database_url or "sqlite:///./test.db"
        if async_database_url is None:
            os.environ.pop("ASYNC_DATABASE_URL", None)
        else:
            os.environ["ASYNC_DATABASE_URL"] = async_database_url
        for derived_engine in derived_engines:
            derived_engine.dispose()
        for derived_async_engine in derived_async_engines:
            asyncio.run(derived_async_engine.dispose())
        module = importlib.reload(db_session_module)
        module.engine.dispose()
        asyncio.run(module.async_engine.dispose())
        if initial_engine is not module.engine:
            initial_engine.dispose()
        if initial_async_engine is not module.async_engine:
            asyncio.run(initial_async_engine.dispose())

