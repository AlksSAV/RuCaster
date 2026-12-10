"""
RuCaster — конфигурация.
Все значения читаются из .env, дефолты заданы здесь.
"""

from __future__ import annotations

import logging
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger("rucaster")

#: Плейсхолдер из .env.example: с таким ключом подписанные JWT предсказуемы.
INSECURE_JWT_SECRET = "CHANGE_ME_TO_A_SECURE_RANDOM_STRING"

#: Минимальная длина секрета для HS256 (32 байта = 256 бит, размер ключа алгоритма).
MIN_JWT_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- приложение ---
    app_name: str = "RuCaster"
    version: str = "0.1.0"
    debug: bool = False

    # --- бд ---
    database_url: str = "sqlite+aiosqlite:///./data/rucaster.db"

    # --- JWT ---
    jwt_secret_key: str = INSECURE_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60 * 24 * 7  # 7 дней
    #: Разрешить старт с плейсхолдером секрета (только для демо/локальных прогонов).
    allow_insecure_jwt_secret: bool = False

    # --- NTRIP ---
    ntrip_host: str = "0.0.0.0"
    ntrip_port: int = 2101

    # --- HTTP сервер ---
    http_host: str = "0.0.0.0"
    http_port: int = 8001

    # --- лимиты ---
    max_connections: int = 2000
    max_connections_per_ip: int = 50

    # --- записи (статика) ---
    records_dir: str = "./data/records"
    default_record_duration_s: int = 8 * 60 * 60  # 8 часов
    max_record_duration_s: int = 24 * 60 * 60  # 24 часа
    retention_days: int = 3

    # --- WebSocket ---
    ws_heartbeat_interval_s: float = 30.0

    # --- безопасность ---
    bcrypt_rounds: int = 12
    max_login_attempts: int = 5
    login_lockout_seconds: int = 300  # 5 минут

    @property
    def is_dev(self) -> bool:
        return self.debug

    @property
    def jwt_secret_problem(self) -> str | None:
        """Почему JWT-секрет небезопасен, или None, если он в порядке.

        Плейсхолдер из .env.example и короткие ключи делают подпись
        предсказуемой (HS256 требует ключ от 256 бит).
        """
        secret = self.jwt_secret_key
        if secret == INSECURE_JWT_SECRET:
            return (
                "JWT_SECRET_KEY остался плейсхолдером из .env.example — "
                "все токены можно подделать. Сгенерируйте секрет: "
                'python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        if len(secret) < MIN_JWT_SECRET_LENGTH:
            return (
                f"JWT_SECRET_KEY короче {MIN_JWT_SECRET_LENGTH} символов "
                f"({len(secret)}) — для HS256 нужен ключ от 256 бит."
            )
        return None

    def validate_security(self) -> None:
        """Проверить критичные настройки безопасности перед стартом.

        Небезопасный секрет в debug-режиме (локальная разработка) только
        предупреждает, иначе приложение отказывается стартовать: в проде
        с известным ключом можно выпустить себе любой токен.
        ALLOW_INSECURE_JWT_SECRET=true снимает отказ (демо-стенды).
        """
        problem = self.jwt_secret_problem
        if problem is None:
            return
        if self.allow_insecure_jwt_secret:
            log.warning("%s (ALLOW_INSECURE_JWT_SECRET=true)", problem)
            return
        if self.debug:
            log.warning("%s Продолжаю: DEBUG=true (только для разработки).", problem)
            return
        raise RuntimeError(
            f"{problem} Старт остановлен. Для локальной разработки: DEBUG=true, "
            "для демо-стенда: ALLOW_INSECURE_JWT_SECRET=true."
        )

    @property
    def data_dir(self) -> Path:
        """Каталог данных (SQLite, записи). Отсчитывается от корня backend."""
        return Path(__file__).resolve().parents[2] / "data"

    def ensure_dirs(self) -> None:
        """Создать каталоги данных до инициализации БД."""
        Path(self.records_dir).mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite"):
            db_path = self.database_url.split("///")[-1]
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
