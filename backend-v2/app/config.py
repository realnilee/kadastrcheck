"""Настройки из backend-v2/.env (шаблон — .env.example)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


# --- LLM (тот же переключатель, что в старом backend/: ollama локально или API Claude) ---
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")

# --- Веб ---
# frontend-v2 по умолчанию запускается на 3001, чтобы не конфликтовать со старым frontend/ (3000).
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3001").rstrip("/")
# Адрес самого API снаружи: из него строятся ссылки на фото (img src на страницах фронтенда).
API_PUBLIC_URL = os.getenv("API_PUBLIC_URL", "http://localhost:8001").rstrip("/")
# Адрес, по которому покупатель открывает публичную страницу — нужен для ссылок в Telegram.
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", FRONTEND_ORIGIN).rstrip("/")

# --- Сессии ---
INSECURE_DEFAULT_JWT_SECRET = "dev-insecure-secret-change-me"
JWT_SECRET = os.getenv("JWT_SECRET", INSECURE_DEFAULT_JWT_SECRET)
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "72"))
SECURE_COOKIES = _bool("SECURE_COOKIES", False)
# Отличается от cookie старого backend/ ("session"): cookie привязаны к хосту, а не к порту,
# и на localhost два приложения с одинаковым именем cookie выкидывали бы друг друга из сессии.
SESSION_COOKIE_NAME = "kadastrio_session"
ALLOW_REGISTRATION = _bool("ALLOW_REGISTRATION", True)

# --- Telegram (необязательно: без токена уведомления просто выключены) ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_BOT_USERNAME = os.getenv("TELEGRAM_BOT_USERNAME", "").strip().lstrip("@")

# --- Адреса и кадастр ---
# Ключ DaData (бесплатно после регистрации на dadata.ru): подсказки адреса при вводе и адрес по
# кадастровому номеру. Без ключа подсказки идут через Photon (OpenStreetMap), медленнее.
DADATA_API_KEY = os.getenv("DADATA_API_KEY", "").strip()
# Запрос в НСПД (Росреестр) по кадастровому номеру. Работает только с российского IP без VPN.
CADASTRE_NSPD = _bool("CADASTRE_NSPD", True)

# --- Фоновые задачи (геокодинг, окружение, тексты ИИ). В тестах выключаются. ---
BACKGROUND_JOBS = _bool("BACKGROUND_JOBS", True)

# Радиус, в котором собираем окружение объекта (OSM).
LOCATION_RADIUS_M = int(os.getenv("LOCATION_RADIUS_M", "1000"))

DB_PATH = Path(os.getenv("KADASTRIO_DB") or BASE_DIR / "kadastrio.db")  # своя база для e2e-проверок
KNOWLEDGE_DIR = Path(__file__).resolve().parent / "knowledge"
