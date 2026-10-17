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

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS scoring_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    weight_footfall REAL NOT NULL,
    weight_competition REAL NOT NULL,
    weight_accessibility REAL NOT NULL,
    weight_affordability REAL NOT NULL,
    max_rent_per_m2 REAL,
    max_competitors_count INTEGER,
    min_population_estimate INTEGER,
    max_estimated_startup_cost REAL,
    max_nearest_transit_distance_m REAL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS comparisons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    profile_id INTEGER REFERENCES scoring_profiles(id),
    business_type TEXT NOT NULL,
    custom_business_label TEXT,
    radius_m INTEGER NOT NULL,
    rentable_area_m2 REAL,
    has_renovation INTEGER NOT NULL DEFAULT 0,
    rent_override_per_m2 REAL,
    status TEXT NOT NULL,
    created_at REAL NOT NULL,
    summary TEXT,
    screening_top_n INTEGER,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS comparison_points (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    comparison_id INTEGER NOT NULL REFERENCES comparisons(id),
    lat REAL NOT NULL,
    lng REAL NOT NULL,
    label TEXT NOT NULL,
    status TEXT NOT NULL,
    result_json TEXT,
    error_message TEXT,
    completed_at REAL,
    is_finalist INTEGER NOT NULL DEFAULT 0
);
"""


# timeout=10 — сколько sqlite3 ждёт освобождения блокировки перед тем, как бросить
# "database is locked", вместо дефолтных 5с. С WAL-режимом (включается в init_db)
# читатели (например, поллинг статуса сравнения) не блокируются писателем вообще,
# это просто дополнительный запас на случай конкурентных записей.
_CONNECT_TIMEOUT_S = 10


@contextmanager
def _connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=_CONNECT_TIMEOUT_S)
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def _connect_rows():
    """Как _connect(), но строки возвращаются в виде sqlite3.Row (dict-подобный доступ) —
    удобнее для таблиц с десятком столбцов, где ручная распаковка тюплов утомительна."""
    conn = sqlite3.connect(config.DB_PATH, timeout=_CONNECT_TIMEOUT_S)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with _connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(_SCHEMA)
        # Нет формального инструмента миграций (Alembic и т.п.) — для единственного
        # столбца, добавленного после первого релиза таблицы, проще и честнее
        # проверить и добавить его тут, чем держать отдельный migrations/.
        existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(comparisons)")}
        if "summary" not in existing_columns:
            conn.execute("ALTER TABLE comparisons ADD COLUMN summary TEXT")
        if "screening_top_n" not in existing_columns:
            conn.execute("ALTER TABLE comparisons ADD COLUMN screening_top_n INTEGER")
        if "error_message" not in existing_columns:
            conn.execute("ALTER TABLE comparisons ADD COLUMN error_message TEXT")
        existing_point_columns = {row[1] for row in conn.execute("PRAGMA table_info(comparison_points)")}
        if "is_finalist" not in existing_point_columns:
            conn.execute("ALTER TABLE comparison_points ADD COLUMN is_finalist INTEGER NOT NULL DEFAULT 0")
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


# --- users ---


def create_user(email: str, password_hash: str, display_name: str) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, display_name, created_at) VALUES (?, ?, ?, ?)",
            (email, password_hash, display_name, time.time()),
        )
        conn.commit()
        return cur.lastrowid


def get_user_by_email(email: str) -> dict | None:
    with _connect_rows() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> dict | None:
    with _connect_rows() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


# --- scoring_profiles ---


def create_scoring_profile(user_id: int, name: str, weights: dict, constraints: dict) -> int:
    with _connect() as conn:
        cur = conn.execute(
            """INSERT INTO scoring_profiles (
                user_id, name, weight_footfall, weight_competition, weight_accessibility,
                weight_affordability, max_rent_per_m2, max_competitors_count,
                min_population_estimate, max_estimated_startup_cost,
                max_nearest_transit_distance_m, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id, name,
                weights["footfall"], weights["competition"], weights["accessibility"], weights["affordability"],
                constraints.get("max_rent_per_m2"), constraints.get("max_competitors_count"),
                constraints.get("min_population_estimate"), constraints.get("max_estimated_startup_cost"),
                constraints.get("max_nearest_transit_distance_m"), time.time(),
            ),
        )
        conn.commit()
        return cur.lastrowid


def update_scoring_profile(profile_id: int, user_id: int, name: str, weights: dict, constraints: dict) -> bool:
    with _connect() as conn:
        cur = conn.execute(
            """UPDATE scoring_profiles SET
                name = ?, weight_footfall = ?, weight_competition = ?, weight_accessibility = ?,
                weight_affordability = ?, max_rent_per_m2 = ?, max_competitors_count = ?,
                min_population_estimate = ?, max_estimated_startup_cost = ?,
                max_nearest_transit_distance_m = ?
            WHERE id = ? AND user_id = ?""",
            (
                name,
                weights["footfall"], weights["competition"], weights["accessibility"], weights["affordability"],
                constraints.get("max_rent_per_m2"), constraints.get("max_competitors_count"),
                constraints.get("min_population_estimate"), constraints.get("max_estimated_startup_cost"),
                constraints.get("max_nearest_transit_distance_m"),
                profile_id, user_id,
            ),
        )
        conn.commit()
        return cur.rowcount > 0


def list_scoring_profiles(user_id: int) -> list[dict]:
    with _connect_rows() as conn:
        rows = conn.execute(
            "SELECT * FROM scoring_profiles WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_scoring_profile(profile_id: int, user_id: int) -> dict | None:
    with _connect_rows() as conn:
        row = conn.execute(
            "SELECT * FROM scoring_profiles WHERE id = ? AND user_id = ?", (profile_id, user_id)
        ).fetchone()
    return dict(row) if row else None


def get_scoring_profile_by_id(profile_id: int) -> dict | None:
    """Без фильтра по user_id — для фонового раннера (jobs.py), см. get_comparison_by_id."""
    with _connect_rows() as conn:
        row = conn.execute("SELECT * FROM scoring_profiles WHERE id = ?", (profile_id,)).fetchone()
    return dict(row) if row else None


def delete_scoring_profile(profile_id: int, user_id: int) -> bool:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM scoring_profiles WHERE id = ? AND user_id = ?", (profile_id, user_id))
        conn.commit()
        return cur.rowcount > 0


# --- comparisons ---


def create_comparison(
    user_id: int,
    profile_id: int | None,
    business_type: str,
    custom_business_label: str | None,
    radius_m: int,
    rentable_area_m2: float | None,
    has_renovation: bool,
    rent_override_per_m2: float | None,
    points: list[dict],
    screening_top_n: int | None = None,
) -> int:
    with _connect() as conn:
        cur = conn.execute(
            """INSERT INTO comparisons (
                user_id, profile_id, business_type, custom_business_label, radius_m,
                rentable_area_m2, has_renovation, rent_override_per_m2, status, created_at,
                screening_top_n
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'queued', ?, ?)""",
            (
                user_id, profile_id, business_type, custom_business_label, radius_m,
                rentable_area_m2, int(has_renovation), rent_override_per_m2, time.time(),
                screening_top_n,
            ),
        )
        comparison_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO comparison_points (comparison_id, lat, lng, label, status) VALUES (?, ?, ?, ?, 'queued')",
            [(comparison_id, p["lat"], p["lng"], p["label"]) for p in points],
        )
        conn.commit()
        return comparison_id


# Статусы, которые считаются "активными" — ограничиваем, сколько их может быть у
# одного пользователя одновременно (см. routers/comparisons.py), чтобы один аккаунт
# не мог запустить неограниченное число параллельных фоновых джоб (каждая — до 40
# последовательных вызовов внешних API и, при LLM_PROVIDER=anthropic, платных LLM-запросов).
ACTIVE_COMPARISON_STATUSES = ("queued", "running", "detailing")


def count_active_comparisons(user_id: int) -> int:
    with _connect() as conn:
        placeholders = ",".join("?" * len(ACTIVE_COMPARISON_STATUSES))
        row = conn.execute(
            f"SELECT COUNT(*) FROM comparisons WHERE user_id = ? AND status IN ({placeholders})",
            (user_id, *ACTIVE_COMPARISON_STATUSES),
        ).fetchone()
    return row[0]


def list_comparisons(user_id: int) -> list[dict]:
    with _connect_rows() as conn:
        rows = conn.execute(
            "SELECT * FROM comparisons WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_comparison(comparison_id: int, user_id: int) -> dict | None:
    with _connect_rows() as conn:
        row = conn.execute(
            "SELECT * FROM comparisons WHERE id = ? AND user_id = ?", (comparison_id, user_id)
        ).fetchone()
    return dict(row) if row else None


def get_comparison_by_id(comparison_id: int) -> dict | None:
    """Без фильтра по user_id — для фонового раннера (jobs.py), у которого нет
    запроса/сессии пользователя, только comparison_id."""
    with _connect_rows() as conn:
        row = conn.execute("SELECT * FROM comparisons WHERE id = ?", (comparison_id,)).fetchone()
    return dict(row) if row else None


def update_comparison_status(comparison_id: int, status: str) -> None:
    with _connect() as conn:
        conn.execute("UPDATE comparisons SET status = ? WHERE id = ?", (status, comparison_id))
        conn.commit()


def save_comparison_summary(comparison_id: int, summary: str) -> None:
    with _connect() as conn:
        conn.execute("UPDATE comparisons SET summary = ? WHERE id = ?", (summary, comparison_id))
        conn.commit()


def save_comparison_error(comparison_id: int, error_message: str) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE comparisons SET status = 'error', error_message = ? WHERE id = ?",
            (error_message, comparison_id),
        )
        conn.commit()


def get_comparison_points(comparison_id: int) -> list[dict]:
    with _connect_rows() as conn:
        rows = conn.execute(
            "SELECT * FROM comparison_points WHERE comparison_id = ? ORDER BY id", (comparison_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def update_point_status(point_id: int, status: str) -> None:
    with _connect() as conn:
        conn.execute("UPDATE comparison_points SET status = ? WHERE id = ?", (status, point_id))
        conn.commit()


def mark_point_finalist(point_id: int) -> None:
    with _connect() as conn:
        conn.execute("UPDATE comparison_points SET is_finalist = 1 WHERE id = ?", (point_id,))
        conn.commit()


def save_point_result(point_id: int, result: dict) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE comparison_points SET status = 'done', result_json = ?, completed_at = ? WHERE id = ?",
            (json.dumps(result, ensure_ascii=False), time.time(), point_id),
        )
        conn.commit()


def save_point_error(point_id: int, error_message: str) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE comparison_points SET status = 'error', error_message = ?, completed_at = ? WHERE id = ?",
            (error_message, time.time(), point_id),
        )
        conn.commit()
