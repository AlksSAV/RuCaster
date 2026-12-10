"""Тесты валидации конфигурации безопасности (I-006)."""

from __future__ import annotations

import pytest
from app.core.config import INSECURE_JWT_SECRET, MIN_JWT_SECRET_LENGTH, Settings

GOOD_SECRET = "x" * (MIN_JWT_SECRET_LENGTH + 16)


def make(**overrides: object) -> Settings:
    """Settings без чтения .env: env_file=None, только явные значения."""
    return Settings(_env_file=None, **overrides)  # type: ignore[call-arg]


class TestJwtSecretProblem:
    def test_placeholder_detected(self):
        assert make(jwt_secret_key=INSECURE_JWT_SECRET).jwt_secret_problem

    def test_empty_secret_detected(self):
        assert make(jwt_secret_key="").jwt_secret_problem

    def test_short_secret_detected(self):
        problem = make(jwt_secret_key="short").jwt_secret_problem
        assert problem is not None and "символов" in problem

    def test_strong_secret_ok(self):
        assert make(jwt_secret_key=GOOD_SECRET).jwt_secret_problem is None


class TestValidateSecurity:
    def test_strong_secret_passes(self):
        make(jwt_secret_key=GOOD_SECRET).validate_security()

    def test_raises_in_production(self):
        with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
            make(jwt_secret_key=INSECURE_JWT_SECRET, debug=False).validate_security()

    def test_debug_only_warns(self, caplog):
        make(jwt_secret_key=INSECURE_JWT_SECRET, debug=True).validate_security()
        assert any("JWT_SECRET_KEY" in r.message for r in caplog.records)

    def test_explicit_opt_out(self, caplog):
        make(
            jwt_secret_key=INSECURE_JWT_SECRET,
            debug=False,
            allow_insecure_jwt_secret=True,
        ).validate_security()
        assert any("ALLOW_INSECURE_JWT_SECRET" in r.message for r in caplog.records)
