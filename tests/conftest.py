"""
Pytest configuration and shared fixtures.
"""
import os
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from unittest.mock import AsyncMock, MagicMock

# Use in-memory SQLite for tests (no Postgres needed)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
os.environ.setdefault("CELERY_BROKER_URL", "memory://")
os.environ.setdefault("CELERY_RESULT_BACKEND", "cache+memory://")
os.environ.setdefault("JWT_SECRET_KEY", "test_secret_key_min_32_chars_long_ok")
os.environ.setdefault("ANTHROPIC_API_KEY", "sk-ant-test")
os.environ.setdefault("QDRANT_API_KEY", "test")
os.environ.setdefault("SECRET_SALT", "test_salt")
os.environ.setdefault("REDIS_PASSWORD", "test")
os.environ.setdefault("ALLOW_EGRESS", "false")


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture
def test_user_data():
    return {
        "email": "test@agency.nl",
        "password": "SecurePassword123!",
        "full_name": "Test User",
        "role": "strateeg",
        "team": "team_a",
    }


@pytest.fixture
def admin_user_data():
    return {
        "email": "admin@agency.nl",
        "password": "AdminPassword123!",
        "full_name": "Admin User",
        "role": "admin",
        "team": None,
    }
