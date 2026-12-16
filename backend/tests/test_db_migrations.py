"""Тесты миграции схемы БД (B-004: relay-колонки на старой dev-БД)."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings
from app.db.models import Base
from app.db.session import _sync_upgrade
from sqlalchemy import create_engine, inspect, text

BASE_REVISION = "13e3d41eb899"
HEAD_REVISION = "794227dee3aa"
RELAY_COLUMNS = {
    "relay_host",
    "relay_port",
    "relay_mountpoint",
    "relay_user",
    "relay_password",
}


def _columns(db_path: Path, table: str) -> set[str]:
    engine = create_engine(f"sqlite:///{db_path}")
    try:
        return {col["name"] for col in inspect(engine).get_columns(table)}
    finally:
        engine.dispose()


def _alembic_version(db_path: Path) -> str | None:
    engine = create_engine(f"sqlite:///{db_path}")
    try:
        with engine.connect() as conn:
            row = conn.execute(text("SELECT version_num FROM alembic_version")).first()
            return row[0] if row else None
    finally:
        engine.dispose()


def _make_legacy_db(db_path: Path, *, stamped: bool) -> None:
    """БД, созданная старым create_all: все таблицы, но без relay-колонок."""
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for name in sorted(RELAY_COLUMNS):
            conn.execute(text(f"ALTER TABLE proxies DROP COLUMN {name}"))
        conn.execute(
            text(
                "INSERT INTO users (id, username, email, password_hash, role, status,"
                " quotas_sources, quotas_substitutions, can_record, created_at, updated_at)"
                " VALUES ('u1', 'legacy', 'legacy@example.com', 'hash', 'user', 'approved',"
                " 5, 5, 0, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO proxies (id, owner_id, source_mountpoint, target_mountpoint,"
                " mode, is_active, created_at)"
                " VALUES ('p1', 'u1', 'BASE1', 'BASE1_SHIFTED', 'absolute', 1,"
                " '2026-12-01 00:00:00')"
            )
        )
        if stamped:
            conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            conn.execute(
                text(f"INSERT INTO alembic_version (version_num) VALUES ('{BASE_REVISION}')")
            )
    engine.dispose()


def _use_db(monkeypatch, db_path: Path) -> None:
    monkeypatch.setattr(settings, "database_url", f"sqlite+aiosqlite:///{db_path.as_posix()}")


class TestSyncUpgradeLegacyDb:
    def test_stamped_old_db_gets_relay_columns(self, tmp_path, monkeypatch):
        """Старая БД со stamp head: upgrade применяет 0002 и добавляет колонки."""
        db_path = tmp_path / "rucaster.db"
        _make_legacy_db(db_path, stamped=True)
        assert not (RELAY_COLUMNS & _columns(db_path, "proxies"))

        _use_db(monkeypatch, db_path)
        _sync_upgrade()

        assert RELAY_COLUMNS <= _columns(db_path, "proxies")
        assert _alembic_version(db_path) == HEAD_REVISION
        # существующие данные не потеряны
        engine = create_engine(f"sqlite:///{db_path}")
        try:
            with engine.connect() as conn:
                row = conn.execute(
                    text("SELECT source_mountpoint, mode FROM proxies WHERE id = 'p1'")
                ).one()
                assert tuple(row) == ("BASE1", "absolute")
        finally:
            engine.dispose()

    def test_unstamped_old_db_is_stamped_to_base_then_upgraded(self, tmp_path, monkeypatch):
        """Старая БД без alembic_version: stamp на базу, затем upgrade head."""
        db_path = tmp_path / "rucaster.db"
        _make_legacy_db(db_path, stamped=False)

        _use_db(monkeypatch, db_path)
        _sync_upgrade()

        assert RELAY_COLUMNS <= _columns(db_path, "proxies")
        assert _alembic_version(db_path) == HEAD_REVISION

    def test_idempotent_when_columns_already_exist(self, tmp_path, monkeypatch):
        """БД с relay-колонками и версией base: 0002 ничего не ломает."""
        db_path = tmp_path / "rucaster.db"
        _make_legacy_db(db_path, stamped=True)
        engine = create_engine(f"sqlite:///{db_path}")
        with engine.begin() as conn:
            for name in sorted(RELAY_COLUMNS):
                conn.execute(text(f"ALTER TABLE proxies ADD COLUMN {name} VARCHAR(255)"))
        engine.dispose()

        _use_db(monkeypatch, db_path)
        _sync_upgrade()

        assert RELAY_COLUMNS <= _columns(db_path, "proxies")
        assert _alembic_version(db_path) == HEAD_REVISION

    def test_fresh_empty_db_created_by_migrations(self, tmp_path, monkeypatch):
        """Пустая БД: upgrade head создаёт все таблицы с relay-колонками."""
        db_path = tmp_path / "rucaster.db"

        _use_db(monkeypatch, db_path)
        _sync_upgrade()

        assert RELAY_COLUMNS <= _columns(db_path, "proxies")
        assert _alembic_version(db_path) == HEAD_REVISION
