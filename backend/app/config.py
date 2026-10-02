import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

GIS2_API_KEY = os.getenv("GIS2_API_KEY", "").strip()
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:3000")

DB_PATH = Path(__file__).resolve().parent.parent / "cache.db"
RENT_REFERENCE_PATH = Path(__file__).resolve().parent / "data" / "rent_reference.json"

CACHE_TTL_SECONDS = 24 * 60 * 60
