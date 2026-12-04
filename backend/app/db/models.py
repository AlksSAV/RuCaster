"""Модели SQLAlchemy.

Схема описана в стиле SQLAlchemy 2.0 (``Mapped[...]`` + ``mapped_column()``),
чтобы mypy strict видел типы атрибутов экземпляров (``str``/``int``/...),
а не обёртки ``Column[...]``. DDL при этом не меняется: типы, длины,
индексы и ограничения остаются прежними.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


# ---------- пользователь ----------
class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        Enum("user", "admin", name="user_role"), default="user", nullable=False
    )
    status: Mapped[str] = mapped_column(
        Enum("pending", "approved", "blocked", name="user_status"),
        default="pending",
        nullable=False,
    )
    quotas_sources: Mapped[int] = mapped_column(Integer, default=10)
    quotas_substitutions: Mapped[int] = mapped_column(Integer, default=10)
    can_record: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_now,
        onupdate=_now,
    )

    sources: Mapped[list[SourceModel]] = relationship(back_populates="owner")
    records: Mapped[list[RecordModel]] = relationship(back_populates="owner")
    proxies: Mapped[list[ProxyModel]] = relationship(back_populates="owner")


# ---------- источник (база) ----------
class SourceModel(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    mountpoint: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password: Mapped[str] = mapped_column(String(128), nullable=False)
    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    host: Mapped[str | None] = mapped_column(String(45), nullable=True)
    port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    height: Mapped[float | None] = mapped_column(Float, nullable=True)
    antenna: Mapped[str | None] = mapped_column(Text, nullable=True)
    receiver: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_now,
        onupdate=_now,
    )

    owner: Mapped[UserModel] = relationship(back_populates="sources")
    clients: Mapped[list[ClientModel]] = relationship(back_populates="source")


# ---------- клиент (ровер) ----------
class ClientModel(Base):
    __tablename__ = "clients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    mountpoint_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sources.id"), nullable=False
    )
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)
    ip_address: Mapped[str] = mapped_column(String(45), nullable=False)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    connected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    disconnected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    bytes_sent: Mapped[int] = mapped_column(Integer, default=0)
    bytes_received: Mapped[int] = mapped_column(Integer, default=0)
    fix_quality: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    num_sats: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hdop: Mapped[float | None] = mapped_column(Float, nullable=True)

    source: Mapped[SourceModel] = relationship(back_populates="clients")

    # индексы для быстрого поиска по маунту и IP
    __table_args__ = (
        Index("ix_clients_mountpoint_id", "mountpoint_id"),
        Index("ix_clients_ip", "ip_address"),
    )


# ---------- запись (статика) ----------
class RecordModel(Base):
    __tablename__ = "records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    mountpoint_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("sources.id"), nullable=False
    )
    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    duration: Mapped[int] = mapped_column(Integer, nullable=False)
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    bytes_total: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)

    owner: Mapped[UserModel] = relationship(back_populates="records")


# ---------- подмена координат ----------
class ProxyModel(Base):
    __tablename__ = "proxies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id"), nullable=False)
    source_mountpoint: Mapped[str] = mapped_column(String(50), nullable=False)
    target_mountpoint: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    mode: Mapped[str] = mapped_column(Enum("relay", "absolute", "offset", name="proxy_mode"))
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    z: Mapped[float | None] = mapped_column(Float, nullable=True)
    de: Mapped[float | None] = mapped_column(Float, nullable=True)
    dn: Mapped[float | None] = mapped_column(Float, nullable=True)
    du: Mapped[float | None] = mapped_column(Float, nullable=True)
    # relay: параметры внешнего кастера-апстрима
    relay_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    relay_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    relay_mountpoint: Mapped[str | None] = mapped_column(String(50), nullable=True)
    relay_user: Mapped[str | None] = mapped_column(String(50), nullable=True)
    relay_password: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    owner: Mapped[UserModel] = relationship(back_populates="proxies")
