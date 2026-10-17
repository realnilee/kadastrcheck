"""Находится в корне backend/ (не в tests/), чтобы pytest добавил эту директорию в
sys.path и `from app import ...` работало без установки пакета (import mode: prepend,
стандартное поведение pytest для conftest.py без __init__.py по соседству)."""

import pytest
from fastapi.testclient import TestClient

from app import auth, config, db, main


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Каждый тест — в своей БД, не трогает реальный cache.db разработчика."""
    db_path = tmp_path / "test.db"
    monkeypatch.setattr(config, "DB_PATH", db_path)
    yield db_path


@pytest.fixture
def client(temp_db):
    with TestClient(main.app) as c:
        yield c


def make_user(email: str = "test@example.com", password: str = "testpass123", display_name: str = "Test User") -> int:
    return db.create_user(email, auth.hash_password(password), display_name)


def login(client: TestClient, email: str, password: str) -> None:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
