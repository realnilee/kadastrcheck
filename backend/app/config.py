import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GIS2_API_KEY = os.getenv("GIS2_API_KEY", "").strip()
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

DB_PATH = Path(__file__).resolve().parent.parent / "cache.db"
RENT_REFERENCE_PATH = Path(__file__).resolve().parent / "data" / "rent_reference.json"

CACHE_TTL_SECONDS = 24 * 60 * 60
