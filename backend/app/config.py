import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")

# Провайдер LLM: "ollama" (локально, бесплатно, нужен запущенный Ollama) или
# "anthropic" (платный API, используется в хостинг-развёртывании без GPU-сервера).
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").strip().lower()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")

# Секрет для подписи JWT сессионных токенов. В проде обязательно переопределить
# своим случайным значением — дефолт годится только для локальной разработки.
JWT_SECRET = os.getenv("JWT_SECRET", "dev-insecure-secret-change-me")
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "24"))
INSECURE_DEFAULT_JWT_SECRET = "dev-insecure-secret-change-me"

# Флаг Secure на сессионной cookie — раньше выводился из FRONTEND_ORIGIN ("похоже на
# https?"), это легко сломать по невнимательности при деплое. Явный флаг надёжнее:
# по умолчанию False (локальная разработка), при реальном хостинге задать true в .env.
SECURE_COOKIES = os.getenv("SECURE_COOKIES", "false").strip().lower() == "true"

DB_PATH = Path(__file__).resolve().parent.parent / "cache.db"
RENT_REFERENCE_PATH = Path(__file__).resolve().parent / "data" / "rent_reference.json"

CACHE_TTL_SECONDS = 24 * 60 * 60
