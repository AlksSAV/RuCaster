"""Асинхронная сессия БД."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator
from pathlib import Path

from sqlalchemy import create_engine, inspect
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.db.models import Base

engine = create_async_engine(settings.database_url, echo=settings.debug)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Зависимость FastAPI: выдаёт сессию БД на время запроса."""
    async with async_session() as session:
        yield session


# Для кода вне FastAPI-запросов (NTRIP hub и т. п.): async with session_scope() as s:
session_scope = async_session


def _backend_dir() -> Path:
    """Каталог с alembic.ini.

    Порядок поиска:
    1. ``RUCASTER_ALEMBIC_INI`` — явный путь к ini (для нестандартной раскладки).
    2. Каталог исходников ``backend/`` (``parents[2]``) — dev и editable-установка.
    3. Текущий каталог — pip-установка в образе/systemd (``WORKDIR``/``WorkingDirectory``).
    """
    env = os.environ.get("RUCASTER_ALEMBIC_INI")
    if env:
        return Path(env)
    here = Path(__file__).resolve().parents[2]
    for base in (here, Path.cwd()):
        if (base / "alembic.ini").exists():
            return base
    return here


def _sync_upgrade() -> None:
    """Применить миграции Alembic (синхронно, для запуска в отдельном потоке).

    - Пустая БД → ``alembic upgrade head`` создаст схему.
    - Старая dev-БД без ``alembic_version`` (создана через ``create_all``) →
      ``stamp`` на базовую ревизию (не head), затем ``upgrade head``: идемпотентные
      миграции доводят схему до моделей (например, добавляют relay-колонки в
      ``proxies``, которых не было в старом ``create_all``).
    - БД с ``alembic_version`` → ``upgrade head``.
    """
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy.engine import make_url

    backend = _backend_dir()
    cfg = Config(str(backend / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend / "alembic"))

    url = make_url(settings.database_url)
    sync_url = url.set(drivername=url.drivername.replace("+aiosqlite", "").replace("+asyncpg", ""))
    sync_engine = create_engine(sync_url)
    try:
        tables = inspect(sync_engine).get_table_names()
    finally:
        sync_engine.dispose()

    needs_stamp = "users" in tables and "alembic_version" not in tables
    if needs_stamp:
        bases = ScriptDirectory.from_config(cfg).get_bases()
        command.stamp(cfg, bases[0] if len(bases) == 1 else "head")
    command.upgrade(cfg, "head")


async def init_db() -> None:
    """Создать/обновить схему БД миграциями Alembic (Q-004)."""
    await asyncio.to_thread(_sync_upgrade)


async def close_db() -> None:
    """Закрыть все сессии и движок."""
    await engine.dispose()


__all__ = [
    "Base",
    "async_session",
    "close_db",
    "engine",
    "get_session",
    "init_db",
    "session_scope",
]
