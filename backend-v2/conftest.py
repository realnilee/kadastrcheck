"""В корне backend-v2/ (не в tests/), чтобы pytest добавил папку в sys.path и `from app import ...`
работало без установки пакета — как в старом backend/."""

import os

os.environ["BACKGROUND_JOBS"] = "false"  # до импорта app: тесты не ходят в сеть

import pytest
from fastapi.testclient import TestClient

from app import config, db, main
from app.services import ratelimit

OFFICE = {
    "address": "Москва, ул. Тверская, 18",
    "area": "120",
    "price": "18 500 000",
    "cadastral": "77:01:0001001:1234",
    "premisesKind": "Офис",
    "power": "40",
    "noi": "260 000",
    "tenants": "Есть арендатор, договор действует",
    "tax": "Юрлицо, НДС",
    "hasEgrn": True,
    "photos": "10",
}


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "BACKGROUND_JOBS", False)
    # Тесты не зависят от локального .env: никакого настоящего бота, LLM — только подменённая в тесте
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setattr(config, "TELEGRAM_BOT_USERNAME", "")
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(config, "OLLAMA_HOST", "http://127.0.0.1:9")  # закрытый порт: случайный вызов сразу падает
    monkeypatch.setattr(config, "ALLOW_REGISTRATION", True)
    ratelimit.reset()
    db.init_db()
    yield


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


def register(client: TestClient, email: str = "anna@example.com", name: str = "Анна Петрова") -> dict:
    res = client.post("/api/auth/register", json={"name": name, "email": email, "password": "password123"})
    assert res.status_code == 201, res.text
    return res.json()


def create_object(client: TestClient, values: dict | None = None, obj_type: str = "commercial",
                  status: str = "review") -> dict:
    res = client.post("/api/objects", json={"type": obj_type, "values": values or OFFICE, "step": 4, "status": status})
    assert res.status_code == 201, res.text
    return res.json()


def publish(client: TestClient, obj_id: str) -> None:
    res = client.post(f"/api/objects/{obj_id}/publish")
    assert res.status_code == 200, res.text


@pytest.fixture
def owner(client):
    register(client)
    return client
