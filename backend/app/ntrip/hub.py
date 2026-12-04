"""Hub — централизованное управление сессиями NTRIP и состоянием для мониторинга."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from app.core.security import verify_password
from app.db.models import SourceModel, UserModel
from app.db.session import session_scope
from app.gnss.parsers import NmeaGGA, parse_gga
from app.ntrip.server import (
    AUTH_REQUIRED,
    NTRIP_OK,
    SOURCE_OK,
    SOURCE_UNAUTHORIZED,
    build_sourcetable,
)
from app.services.proxy_service import ProxyService
from app.services.rtcm_analysis import RtcmAnalyzer
from app.ws.hub import ws_hub

log = logging.getLogger("rucaster.ntrip")

# Максимальное число записей в кольцевом журнале подключений
_CONNECTION_LOG_SIZE = 200


class ConnectionEntry:
    """Запись кольцевого журнала подключений."""

    __slots__ = (
        "id",
        "type",
        "mountpoint",
        "ip_address",
        "connected_at",
        "disconnected_at",
        "bytes_sent",
        "bytes_received",
    )

    def __init__(self, type: str, mountpoint: str | None, ip_address: str) -> None:
        self.id = str(uuid.uuid4())
        self.type = type
        self.mountpoint = mountpoint
        self.ip_address = ip_address
        self.connected_at = datetime.now(UTC)
        self.disconnected_at: datetime | None = None
        self.bytes_sent = 0
        self.bytes_received = 0


def _peer_ip(peer: str) -> str:
    """IP из 'host:port' (работает и для IPv6-хоста, и для 'unknown')."""
    if peer == "unknown":
        return peer
    head, sep, tail = peer.rpartition(":")
    return head if sep and tail.isdigit() else peer


# Максимальная длина NMEA-строки в буфере восходящего потока ровера
_MAX_NMEA_LINE = 1024


def extract_nmea_lines(buf: bytearray) -> list[str]:
    """Выделить полные NMEA-строки из буфера, остаток оставить в буфере.

    Строки короче 6 символов отбрасываются, переполненный буфер очищается
    (поток может быть не NMEA — например RTCM, тогда байты просто копятся).
    """
    lines: list[str] = []
    while True:
        idx = buf.find(b"\n")
        if idx < 0:
            break
        raw = bytes(buf[:idx])
        del buf[: idx + 1]
        line = raw.decode(errors="replace").strip()
        if len(line) >= 6:
            lines.append(line)
    if len(buf) > _MAX_NMEA_LINE:
        buf.clear()
    return lines


def position_from_gga(gga: NmeaGGA) -> dict[str, Any]:
    """Позиция для мониторинга из распарсенного GGA."""
    return {
        "latitude": gga.latitude,
        "longitude": gga.longitude,
        "fix_quality": gga.fix_quality,
        "num_sats": gga.num_sats,
        "hdop": gga.hdop,
        "altitude": gga.altitude,
        "geoid_sep": gga.geoid_sep,
        "age": gga.age,
    }


class NtripHub:
    """Хаб: активные сессии источников/клиентов, журнал подключений, снимки для API."""

    def __init__(self) -> None:
        self._source_sessions: dict[str, dict[str, Any]] = {}
        self._client_sessions: dict[str, list[dict[str, Any]]] = {}
        self._connections: deque[ConnectionEntry] = deque(maxlen=_CONNECTION_LOG_SIZE)
        self._rejected = 0
        # Накопительные счётчики (не зависят от размера кольцевого журнала)
        self._total_client_connections = 0
        # RTCM-анализ по mountpoint (T-009)
        self._analyzers: dict[str, RtcmAnalyzer] = {}
        # Подписчики на поток источника (T-007: запись в файл)
        self._sinks: dict[str, list[Callable[[bytes], None]]] = {}
        # T-008: proxy-сервис
        self.proxy_service: ProxyService | None = None

    # ---------- учёт в журнале ----------

    def _log_connection(
        self, type: str, mountpoint: str | None, ip_address: str
    ) -> ConnectionEntry:
        entry = ConnectionEntry(type=type, mountpoint=mountpoint, ip_address=ip_address)
        self._connections.append(entry)
        return entry

    @staticmethod
    def _finish_connection(
        entry: ConnectionEntry | None, bytes_sent: int = 0, bytes_received: int = 0
    ) -> None:
        if entry is None or entry.disconnected_at is not None:
            return
        entry.disconnected_at = datetime.now(UTC)
        entry.bytes_sent = bytes_sent
        entry.bytes_received = bytes_received

    def _register_rejection(self) -> None:
        self._rejected += 1

    # ---------- WebSocket-события (T-006) ----------

    async def _emit(self, type: str, data: dict[str, Any]) -> None:
        """Push-событие в дашборд. Ошибки WS не должны влиять на NTRIP-сессии."""
        try:
            await ws_hub.broadcast({"type": type, "data": data})
        except Exception:  # noqa: BLE001 — broad by design: push is best-effort
            log.debug("WS broadcast failed for %s", type, exc_info=True)

    # ---------- NTRIP: sourcetable ----------

    async def handle_sourcetable(
        self, headers: dict[str, str], writer: asyncio.StreamWriter
    ) -> None:
        """Обработка запроса SOURCETABLE."""
        is_ntrip2 = headers.get("ntrip-version", "").startswith("Ntrip/2.0")

        if is_ntrip2:
            body_bytes = build_sourcetable(await self._get_active_sources()).encode("utf-8")
            response = (
                "HTTP/1.1 200 OK\r\n"
                "Server: NTRIP RuCaster/1.0\r\n"
                "Content-Type: gnss/sourcetable\r\n"
                f"Content-Length: {len(body_bytes)}\r\n"
                "Connection: close\r\n\r\n"
            )
            writer.write(response.encode() + body_bytes)
        else:
            body = build_sourcetable(await self._get_active_sources())
            writer.write(("HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r\n" + body).encode())

        await writer.drain()
        writer.close()
        await writer.wait_closed()

    def _get_analyzer(self, mountpoint: str) -> RtcmAnalyzer:
        return self._analyzers.setdefault(mountpoint, RtcmAnalyzer())

    def feed_rtcm(self, mountpoint: str, data: bytes) -> None:
        """Просить анализатор обработать чанк RTCM-потока (вызывать из _read_source_stream)."""
        self._get_analyzer(mountpoint).feed(data)

    def get_analysis(self, mountpoint: str) -> dict[str, Any] | None:
        """Снимок анализа mountpoint (T-009) или None, если сбор не велся."""
        analyzer = self._analyzers.get(mountpoint)
        if analyzer is None:
            return None
        return analyzer.report(connected=self.is_source_connected(mountpoint))

    # ---------- подписка на поток источника (T-007) ----------

    def add_sink(self, mountpoint: str, sink: Callable[[bytes], None]) -> None:
        """Подписать получателя на чанки RTCM-потока mountpoint."""
        self._sinks.setdefault(mountpoint, []).append(sink)

    def remove_sink(self, mountpoint: str, sink: Callable[[bytes], None]) -> None:
        """Отписать получателя (повторный вызов безопасен)."""
        sinks = self._sinks.get(mountpoint)
        if not sinks:
            return
        if sink in sinks:
            sinks.remove(sink)
        if not sinks:
            self._sinks.pop(mountpoint, None)

    def _feed_sinks(self, mountpoint: str, data: bytes) -> None:
        """Отдать чанк подписчикам. Ошибка получателя не должна рвать поток."""
        for sink in list(self._sinks.get(mountpoint, [])):
            try:
                sink(data)
            except Exception:  # noqa: BLE001 — получатель не влияет на NTRIP
                log.exception("Sink failed for %s", mountpoint)

    # ---------- NTRIP: источник (база) ----------

    async def handle_source(
        self,
        mountpoint: str,
        password: str,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        peer: str,
    ) -> None:
        """Обработка входящего подключения от источника (базы): SOURCE <pass> /<mp>."""
        async with session_scope() as session:
            stmt = select(SourceModel).where(SourceModel.mountpoint == mountpoint)
            source = (await session.execute(stmt)).scalar_one_or_none()

        if not source or not verify_password(password, source.password):
            self._register_rejection()
            writer.write(SOURCE_UNAUTHORIZED.encode())
            await writer.drain()
            writer.close()
            return

        writer.write(SOURCE_OK.encode())
        await writer.drain()

        session_id = f"{mountpoint}:{peer}"
        now = datetime.now(UTC)
        self._source_sessions[session_id] = {
            "mountpoint": mountpoint,
            "peer": peer,
            "connected_at": now,
            "last_seen": now,
            "bytes_received": 0,
            "reader": reader,
            "writer": writer,
            "conn": self._log_connection("source", mountpoint, _peer_ip(peer)),
        }

        log.info("Source connected: %s from %s", mountpoint, peer)
        await self._emit(
            "source_connected",
            {"mountpoint": mountpoint, "peer": peer},
        )
        await self._read_source_stream(session_id, mountpoint, reader)

    async def _read_source_stream(
        self, session_id: str, mountpoint: str, reader: asyncio.StreamReader
    ) -> None:
        """Читать поток базы, ретранслировать клиентам и держать журнал."""
        session = self._source_sessions.get(session_id)
        if not session:
            return

        try:
            while True:
                data = await reader.read(65536)
                if not data:
                    break
                session["bytes_received"] += len(data)
                session["last_seen"] = datetime.now(UTC)
                self.feed_rtcm(mountpoint, data)  # T-009: анализ RTCM-потока
                self._feed_sinks(mountpoint, data)  # T-007: запись в файл
                await self._broadcast_to_clients(mountpoint, data)
                await self._broadcast_proxy(mountpoint, data)  # T-008: подмены
        except (ConnectionResetError, BrokenPipeError):
            log.info("Source disconnected: %s", session_id)
        finally:
            self._source_sessions.pop(session_id, None)
            self._finish_connection(
                session.get("conn"), bytes_received=session.get("bytes_received", 0)
            )
            await self._cleanup_client_sessions(mountpoint)
            # T-008: закрыть SHIFTED-клиентов при отключении источника
            await self._cleanup_proxy_client_sessions(mountpoint)
            await self._emit(
                "source_disconnected",
                {
                    "mountpoint": mountpoint,
                    "peer": session.get("peer"),
                    "bytes_received": session.get("bytes_received", 0),
                },
            )

    # ---------- NTRIP: клиент (ровер) ----------

    async def handle_client(
        self,
        mountpoint: str,
        headers: dict[str, str],
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        peer: str,
    ) -> None:
        """Обработка подключения клиента (ровера).

        Метод держит соединение до разрыва: без этого NtripServer закроет сокет
        сразу после возврата из dispatch, и сессия клиента не проживёт и секунды.
        """
        from app.ntrip.server import parse_basic_auth

        credentials = parse_basic_auth(headers.get("authorization", ""))
        if not credentials:
            self._register_rejection()
            writer.write(AUTH_REQUIRED.encode())
            await writer.drain()
            writer.close()
            return

        user, password = credentials

        async with session_scope() as session:
            user_stmt = select(UserModel).where(UserModel.username == user)
            user_model = (await session.execute(user_stmt)).scalar_one_or_none()

        if (
            not user_model
            or user_model.status != "approved"
            or not verify_password(password, user_model.password_hash)
        ):
            self._register_rejection()
            writer.write(AUTH_REQUIRED.encode())
            await writer.drain()
            writer.close()
            return

        async with session_scope() as session:
            source_stmt = select(SourceModel).where(
                SourceModel.mountpoint == mountpoint, SourceModel.is_active
            )
            source = (await session.execute(source_stmt)).scalar_one_or_none()

        # T-008: клиент может подписаться и на target подмены (<mp>_SHIFTED)
        is_proxy_target = False
        if not source and self.proxy_service:
            is_proxy_target = any(
                p["is_active"] and p["target_mountpoint"] == mountpoint
                for p in self.proxy_service.get_all_active()
            )

        if not source and not is_proxy_target:
            # Несуществующий mountpoint — тоже 401 (не раскрываем существование)
            self._register_rejection()
            writer.write(AUTH_REQUIRED.encode())
            await writer.drain()
            writer.close()
            return

        writer.write(NTRIP_OK.encode())
        await writer.drain()

        client_session: dict[str, Any] = {
            "mountpoint": mountpoint,
            "user": user,
            "peer": peer,
            "user_agent": headers.get("user-agent"),
            "connected_at": time.time(),
            "writer": writer,
            "bytes_sent": 0,
            "conn": self._log_connection("client", mountpoint, _peer_ip(peer)),
            # Позиция из GGA заполняется в T-005; position_at — time.time() последнего GGA
            "position": None,
            "position_at": None,
        }

        self._client_sessions.setdefault(mountpoint, []).append(client_session)
        self._total_client_connections += 1
        log.info("Client connected: %s (%s) to %s", peer, user, mountpoint)
        await self._emit(
            "client_connected",
            {"mountpoint": mountpoint, "user": user, "peer": peer},
        )

        # Восходящий поток ровера: буферизуем, ищем NMEA-строки, парсим GGA
        buf = bytearray()
        try:
            while True:
                chunk = await reader.read(4096)
                if not chunk:
                    break
                buf.extend(chunk)
                for line in extract_nmea_lines(buf):
                    gga = parse_gga(line)
                    if gga is not None:
                        client_session["position"] = position_from_gga(gga)
                        client_session["position_at"] = time.time()
                        log.debug(
                            "GGA from %s (%s) at %s: (%.6f, %.6f) q=%d sats=%d",
                            peer,
                            user,
                            mountpoint,
                            gga.latitude,
                            gga.longitude,
                            gga.fix_quality,
                            gga.num_sats,
                        )
        except (ConnectionResetError, BrokenPipeError):
            pass
        finally:
            self._remove_client_session(mountpoint, client_session)
            log.info("Client disconnected: %s (%s) from %s", peer, user, mountpoint)
            await self._emit(
                "client_disconnected",
                {
                    "mountpoint": mountpoint,
                    "user": user,
                    "peer": peer,
                    "bytes_sent": client_session.get("bytes_sent", 0),
                },
            )

    def _remove_client_session(self, mountpoint: str, client_session: dict[str, Any]) -> None:
        clients = self._client_sessions.get(mountpoint)
        if clients and client_session in clients:
            clients.remove(client_session)
            if not clients:
                self._client_sessions.pop(mountpoint, None)
        self._finish_connection(
            client_session.get("conn"), bytes_sent=client_session.get("bytes_sent", 0)
        )

    async def _broadcast_to_clients(self, mountpoint: str, data: bytes) -> None:
        """Переслать данные всем клиентам mountpoint."""
        for client in list(self._client_sessions.get(mountpoint, [])):
            writer = client["writer"]
            if writer.is_closing():
                self._remove_client_session(mountpoint, client)
                continue
            try:
                writer.write(data)
                client["bytes_sent"] += len(data)
            except (ConnectionResetError, BrokenPipeError, RuntimeError):
                log.warning("Client disconnect during broadcast: %s", client["peer"])
                self._remove_client_session(mountpoint, client)

    async def _broadcast_proxy(self, source_mountpoint: str, data: bytes) -> None:
        """T-008: трансформировать поток и разослать клиентам подмен (SHIFTED).

        Оригинал на source_mountpoint остаётся нетронутым; каждый активный
        proxy для этого источника получает свой модифицированный поток на
        target_mountpoint.
        """
        if not self.proxy_service:
            return
        proxies = self.proxy_service.get_active_by_source(source_mountpoint)
        for proxy in proxies:
            target = proxy["target_mountpoint"]
            # relay-поток приходит из отдельной задачи, не из SOURCE-сессии
            if proxy["mode"] == "relay":
                continue
            try:
                transformed = self.proxy_service.transform_chunk(proxy, data)
            except Exception:  # noqa: BLE001 — подмена не должна рвать оригинал
                log.exception("Proxy transform failed for %s", target)
                continue
            if not transformed:
                continue
            await self._broadcast_to_clients(target, transformed)

    async def _cleanup_client_sessions(self, mountpoint: str) -> None:
        """Закрыть клиентов mountpoint при отключении его источника."""
        for client in self._client_sessions.pop(mountpoint, []):
            self._finish_connection(client.get("conn"), bytes_sent=client.get("bytes_sent", 0))
            try:
                client["writer"].close()
            except Exception:
                pass

    async def _cleanup_proxy_client_sessions(self, source_mountpoint: str) -> None:
        """T-008: закрыть клиентов SHIFTED при отключении исходного источника.

        Relay-подмены не зависят от локального SOURCE (поток идёт с внешнего
        кастера), поэтому их цели не закрываем.
        """
        if not self.proxy_service:
            return
        for proxy in self.proxy_service.get_active_by_source(source_mountpoint):
            if proxy["mode"] == "relay":
                continue
            await self._cleanup_client_sessions(proxy["target_mountpoint"])

    async def _get_active_sources(self) -> list[dict[str, str]]:
        """Список активных источников для sourcetable."""
        sources = []
        async with session_scope() as session:
            stmt = select(SourceModel).where(SourceModel.is_active)
            for src in (await session.execute(stmt)).scalars():
                sources.append(
                    {
                        "mountpoint": src.mountpoint,
                        "identifier": src.mountpoint,
                        "format": "RTCM 3",
                        "nav_system": "GPS+GLO+GAL+BDS",
                        "latitude": str(src.latitude or 0),
                        "longitude": str(src.longitude or 0),
                    }
                )
        # T-008: добавить target_mountpoints активных proxy (SHIFTED)
        if self.proxy_service:
            for proxy in self.proxy_service.get_all_active():
                sources.append(
                    {
                        "mountpoint": proxy["target_mountpoint"],
                        "identifier": proxy["target_mountpoint"],
                        "format": "RTCM 3",
                        "nav_system": "GPS+GLO+GAL+BDS",
                        "latitude": "0",
                        "longitude": "0",
                    }
                )
        return sources

    # ---------- мониторинг (T-003) ----------

    def _source_session_of(self, mountpoint: str) -> dict[str, Any] | None:
        """Сессия источника по mountpoint (активная, если база онлайн)."""
        for session in self._source_sessions.values():
            if session["mountpoint"] == mountpoint:
                return session
        return None

    def is_source_connected(self, mountpoint: str) -> bool:
        """Есть ли активная SOURCE-сессия у mountpoint."""
        return self._source_session_of(mountpoint) is not None

    def _all_client_sessions(self) -> list[dict[str, Any]]:
        return [c for clients in self._client_sessions.values() for c in clients]

    def clients_per_mountpoint(self) -> dict[str, int]:
        """Число подключённых роверов по mountpoint."""
        return {mp: len(clients) for mp, clients in self._client_sessions.items() if clients}

    async def get_status(self) -> dict[str, Any]:
        """Снимок состояния кастера: источники (из БД) с признаком онлайн из сессий."""
        async with session_scope() as session:
            rows = (await session.execute(select(SourceModel))).scalars().all()

        clients_per_mp = self.clients_per_mountpoint()
        sources = []
        for src in rows:
            sess = self._source_session_of(src.mountpoint)
            sources.append(
                {
                    "mountpoint": src.mountpoint,
                    "alive": sess is not None,
                    "peer": sess["peer"] if sess else None,
                    "clients": clients_per_mp.get(src.mountpoint, 0),
                    "last_seen": sess["last_seen"] if sess else None,
                    "bytes_received": sess["bytes_received"] if sess else 0,
                    "latitude": src.latitude,
                    "longitude": src.longitude,
                    "height": src.height,
                    "antenna": src.antenna,
                    "receiver": src.receiver,
                }
            )

        return {
            "sources": sources,
            "clients": clients_per_mp,
            "total_clients": sum(clients_per_mp.values()),
            "rejected_connections": self._rejected,
        }

    def get_clients(self) -> list[dict[str, Any]]:
        """Подключённые роверы (позиционные поля заполнятся в T-005)."""
        now = time.time()
        result = []
        for c in self._all_client_sessions():
            pos = c.get("position") or {}
            result.append(
                {
                    "mountpoint": c["mountpoint"],
                    "ip": c["peer"],
                    "user_agent": c.get("user_agent"),
                    "connected_s": round(now - c["connected_at"], 3),
                    "fix_quality": pos.get("fix_quality"),
                    "num_sats": pos.get("num_sats"),
                    "latitude": pos.get("latitude"),
                    "longitude": pos.get("longitude"),
                    "age_seconds": self._position_age(c, now),
                }
            )
        return result

    def get_positions(self) -> list[dict[str, Any]]:
        """Позиции роверов. Координаты появятся после T-005 (разбор GGA)."""
        now = time.time()
        result = []
        for c in self._all_client_sessions():
            pos = c.get("position") or {}
            position_at = c.get("position_at")
            result.append(
                {
                    "mountpoint": c["mountpoint"],
                    "ip": c["peer"],
                    "latitude": pos.get("latitude"),
                    "longitude": pos.get("longitude"),
                    "fix_quality": pos.get("fix_quality"),
                    "num_sats": pos.get("num_sats"),
                    "hdop": pos.get("hdop"),
                    "altitude": pos.get("altitude"),
                    "geoid_sep": pos.get("geoid_sep"),
                    "age": pos.get("age"),
                    "updated_at": (
                        datetime.fromtimestamp(position_at, UTC) if position_at else None
                    ),
                    "age_seconds": self._position_age(c, now),
                }
            )
        return result

    @staticmethod
    def _position_age(client: dict[str, Any], now: float) -> float | None:
        """Сколько секунд прошло с последнего GGA от ровера."""
        position_at = client.get("position_at")
        return round(now - position_at, 3) if position_at else None

    def get_connections(self, limit: int = 50) -> list[dict[str, Any]]:
        """Кольцевой журнал подключений, свежие первыми."""
        entries = list(self._connections)
        if limit > 0:
            entries = entries[-limit:]
        return [
            {
                "id": e.id,
                "type": e.type,
                "mountpoint": e.mountpoint,
                "ip_address": e.ip_address,
                "connected_at": e.connected_at,
                "disconnected_at": e.disconnected_at,
                "bytes_sent": e.bytes_sent,
                "bytes_received": e.bytes_received,
            }
            for e in reversed(entries)
        ]

    async def get_statistics(self) -> dict[str, Any]:
        """Накопительная статистика: источники из БД, клиенты — активные сессии."""
        async with session_scope() as session:
            total_sources = len((await session.execute(select(SourceModel.id))).all())

        clients_per_mp = self.clients_per_mountpoint()
        return {
            "total_sources": total_sources,
            "unique_mountpoints": len(clients_per_mp),
            "active_sources": len(self._source_sessions),
            "active_clients": sum(clients_per_mp.values()),
            "total_clients": self._total_client_connections,
        }
