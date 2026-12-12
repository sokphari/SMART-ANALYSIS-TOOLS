from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory = None


def configure_database() -> None:
    global _engine, _session_factory
    settings = get_settings()
    pool_options = {"pool_pre_ping": True}
    if not settings.database_url.startswith("sqlite"):
        pool_options.update(pool_size=5, max_overflow=10)
    _engine = create_async_engine(settings.database_url, **pool_options)
    _session_factory = async_sessionmaker(_engine, expire_on_commit=False, class_=AsyncSession)


def get_engine():
    global _engine
    if _engine is None:
        configure_database()
    return _engine


def get_session_factory():
    global _session_factory
    if _session_factory is None:
        configure_database()
    return _session_factory


async def get_db() -> AsyncIterator[AsyncSession]:
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def database_is_ready() -> bool:
    try:
        async with get_engine().connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


async def close_database() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = _session_factory = None
