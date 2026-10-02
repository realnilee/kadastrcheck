import json
import sqlite3
import time
from contextlib import contextmanager

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS analysis_cache (
    cache_key TEXT PRIMARY KEY,
    response_json TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""


@contextmanager
def _connect():
    conn = sqlite3.connect(config.DB_PATH)
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with _connect() as conn:
        conn.execute(_SCHEMA)
        conn.commit()


def make_cache_key(
    lat: float,
    lng: float,
    radius_m: int,
    business_type: str,
    rent_override: float | None,
    rentable_area_m2: float | None = None,
    has_renovation: bool = False,
) -> str:
    # Округляем координаты, чтобы близкие клики попадали в один кэш
    return (
        f"{round(lat, 4)}:{round(lng, 4)}:{radius_m}:{business_type}:"
        f"{rent_override}:{rentable_area_m2}:{has_renovation}"
    )


def get_cached(cache_key: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT response_json, created_at FROM analysis_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
    if not row:
        return None
    response_json, created_at = row
    if time.time() - created_at > config.CACHE_TTL_SECONDS:
        return None
    return json.loads(response_json)


def set_cached(cache_key: str, response: dict) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO analysis_cache (cache_key, response_json, created_at) VALUES (?, ?, ?)",
            (cache_key, json.dumps(response, ensure_ascii=False), time.time()),
        )
        conn.commit()
