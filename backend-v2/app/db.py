"""SQLite. Изоляция данных по владельцу — в каждом SQL-запросе (WHERE user_id = ?),
а не фильтрацией в коде, тот же принцип, что в старом backend/db.py."""

import json
import secrets
import sqlite3
import time
from contextlib import contextmanager
from typing import Any

from . import config

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'собственник',
    plan TEXT NOT NULL DEFAULT 'Пилот',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS objects (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    type TEXT NOT NULL,
    status TEXT NOT NULL,
    values_json TEXT NOT NULL,
    step INTEGER NOT NULL DEFAULT 0,
    lat REAL,
    lng REAL,
    geocoded_address TEXT,
    -- адрес, по которому считалось окружение: если адрес поменяли, окружение пересчитывается
    location_for_address TEXT,
    location_json TEXT,
    location_status TEXT NOT NULL DEFAULT 'none',
    ai_json TEXT,
    ai_status TEXT NOT NULL DEFAULT 'none',
    ai_input_hash TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    published_at REAL,
    -- мягкое удаление: во фронтенде у удаления есть кнопка «Отменить» (POST /restore)
    deleted_at REAL
);
CREATE INDEX IF NOT EXISTS idx_objects_user ON objects(user_id);

CREATE TABLE IF NOT EXISTS object_photos (
    id TEXT PRIMARY KEY,
    object_id TEXT NOT NULL REFERENCES objects(id),
    position INTEGER NOT NULL,
    mime TEXT NOT NULL,
    data BLOB NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_photos_object ON object_photos(object_id);

CREATE TABLE IF NOT EXISTS leads (
    id TEXT PRIMARY KEY,
    object_id TEXT NOT NULL REFERENCES objects(id),
    name TEXT NOT NULL,
    contact TEXT NOT NULL,
    role TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'page',
    status TEXT NOT NULL DEFAULT 'new',
    consent_at REAL NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_leads_object ON leads(object_id);

CREATE TABLE IF NOT EXISTS object_views (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    object_id TEXT NOT NULL REFERENCES objects(id),
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_views_object ON object_views(object_id);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    object_id TEXT NOT NULL REFERENCES objects(id),
    question TEXT NOT NULL,
    normalized TEXT NOT NULL,
    answered_by TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_object ON chat_messages(object_id);

CREATE TABLE IF NOT EXISTS telegram_links (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    link_code TEXT UNIQUE,
    code_created_at REAL,
    chat_id INTEGER,
    tg_username TEXT,
    linked_at REAL
);
"""

_CONNECT_TIMEOUT_S = 10


@contextmanager
def connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=_CONNECT_TIMEOUT_S)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        # Столбцы, добавленные после первой версии: старые базы дополняем, а не пересоздаём.
        existing = {r[1] for r in conn.execute("PRAGMA table_info(objects)")}
        if existing and "deleted_at" not in existing:
            conn.execute("ALTER TABLE objects ADD COLUMN deleted_at REAL")
        conn.executescript(_SCHEMA)


def query(sql: str, params: tuple = ()) -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


def query_one(sql: str, params: tuple = ()) -> dict | None:
    with connect() as conn:
        row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None


def execute(sql: str, params: tuple = ()) -> sqlite3.Cursor:
    with connect() as conn:
        return conn.execute(sql, params)


def new_id(prefix: str) -> str:
    # Неугадываемый id: он же адрес публичной страницы /o/{id}.
    return f"{prefix}-{secrets.token_hex(5)}"


# --- users ---


def create_user(email: str, password_hash: str, name: str, role: str = "собственник", plan: str = "Пилот") -> int:
    cur = execute(
        "INSERT INTO users (email, password_hash, name, role, plan, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (email, password_hash, name, role, plan, time.time()),
    )
    return cur.lastrowid


def get_user_by_email(email: str) -> dict | None:
    return query_one("SELECT * FROM users WHERE email = ?", (email,))


def get_user_by_id(user_id: int) -> dict | None:
    return query_one("SELECT * FROM users WHERE id = ?", (user_id,))


# --- objects ---


def _decode_object(row: dict | None) -> dict | None:
    if row is None:
        return None
    row["values"] = json.loads(row.pop("values_json"))
    row["location"] = json.loads(row["location_json"]) if row.get("location_json") else None
    row["ai"] = json.loads(row["ai_json"]) if row.get("ai_json") else None
    return row


def create_object(user_id: int, obj_type: str, status: str, values: dict, step: int, obj_id: str | None = None) -> str:
    now = time.time()
    obj_id = obj_id or new_id("o")
    execute(
        """INSERT INTO objects (id, user_id, type, status, values_json, step, created_at, updated_at, published_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            obj_id, user_id, obj_type, status, json.dumps(values, ensure_ascii=False), step, now, now,
            now if status == "published" else None,
        ),
    )
    return obj_id


def update_object(obj_id: str, user_id: int, *, obj_type: str, status: str, values: dict, step: int) -> bool:
    cur = execute(
        """UPDATE objects SET type = ?, status = ?, values_json = ?, step = ?, updated_at = ?,
               published_at = CASE WHEN ? = 'published' THEN COALESCE(published_at, ?) ELSE published_at END
           WHERE id = ? AND user_id = ?""",
        (
            obj_type, status, json.dumps(values, ensure_ascii=False), step, time.time(),
            status, time.time(), obj_id, user_id,
        ),
    )
    return cur.rowcount > 0


def set_object_status(obj_id: str, user_id: int, status: str) -> bool:
    cur = execute(
        """UPDATE objects SET status = ?, updated_at = ?,
               published_at = CASE WHEN ? = 'published' THEN ? ELSE published_at END
           WHERE id = ? AND user_id = ?""",
        (status, time.time(), status, time.time(), obj_id, user_id),
    )
    return cur.rowcount > 0


def delete_object(obj_id: str, user_id: int) -> bool:
    """Мягкое удаление: объект пропадает отовсюду (кабинет, публичная страница, заявки),
    но его можно вернуть через restore_object. Окончательно — purge_object."""
    cur = execute(
        "UPDATE objects SET deleted_at = ? WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
        (time.time(), obj_id, user_id),
    )
    return cur.rowcount > 0


def restore_object(obj_id: str, user_id: int) -> bool:
    cur = execute(
        "UPDATE objects SET deleted_at = NULL WHERE id = ? AND user_id = ? AND deleted_at IS NOT NULL",
        (obj_id, user_id),
    )
    return cur.rowcount > 0


def purge_object(obj_id: str, user_id: int) -> bool:
    with connect() as conn:
        owned = conn.execute("SELECT 1 FROM objects WHERE id = ? AND user_id = ?", (obj_id, user_id)).fetchone()
        if not owned:
            return False
        for table in ("leads", "object_views", "chat_messages", "object_photos"):
            conn.execute(f"DELETE FROM {table} WHERE object_id = ?", (obj_id,))
        conn.execute("DELETE FROM objects WHERE id = ? AND user_id = ?", (obj_id, user_id))
    return True


def get_object(obj_id: str, user_id: int) -> dict | None:
    return _decode_object(query_one(
        "SELECT * FROM objects WHERE id = ? AND user_id = ? AND deleted_at IS NULL", (obj_id, user_id)
    ))


def get_object_any_owner(obj_id: str) -> dict | None:
    """Без фильтра по владельцу — только для публичной страницы и фоновых задач."""
    return _decode_object(query_one("SELECT * FROM objects WHERE id = ? AND deleted_at IS NULL", (obj_id,)))


def list_objects(user_id: int) -> list[dict]:
    rows = query("SELECT * FROM objects WHERE user_id = ? AND deleted_at IS NULL ORDER BY updated_at DESC", (user_id,))
    return [_decode_object(r) for r in rows]


def save_location(obj_id: str, *, status: str, address: str, lat: float | None, lng: float | None,
                  geocoded_address: str | None, location: dict | None) -> None:
    execute(
        """UPDATE objects SET location_status = ?, location_for_address = ?, lat = ?, lng = ?,
               geocoded_address = ?, location_json = ? WHERE id = ?""",
        (
            status, address, lat, lng, geocoded_address,
            json.dumps(location, ensure_ascii=False) if location is not None else None, obj_id,
        ),
    )


def set_location_status(obj_id: str, status: str) -> None:
    execute("UPDATE objects SET location_status = ? WHERE id = ?", (status, obj_id))


def save_ai(obj_id: str, *, status: str, ai: dict | None, input_hash: str | None) -> None:
    execute(
        "UPDATE objects SET ai_status = ?, ai_json = ?, ai_input_hash = ? WHERE id = ?",
        (status, json.dumps(ai, ensure_ascii=False) if ai is not None else None, input_hash, obj_id),
    )


def set_ai_status(obj_id: str, status: str) -> None:
    execute("UPDATE objects SET ai_status = ? WHERE id = ?", (status, obj_id))


def objects_with_stuck_jobs() -> list[str]:
    """Объекты, которые нужно досчитать при старте: задача прервана перезапуском (uvicorn --reload
    перезапускается при каждой правке кода — без этого 'pending' висел бы вечно, ровно такая грабля
    была в старом backend/ со сравнениями точек), не удалась (сеть, Overpass) или ещё не запускалась
    (например, демо-данные залиты с --offline)."""
    rows = query(
        "SELECT id FROM objects WHERE status != 'draft' AND deleted_at IS NULL AND (location_status IN ('none', 'pending', 'failed') "
        "OR ai_status IN ('none', 'pending', 'failed'))"
    )
    return [r["id"] for r in rows]


# --- leads ---


def create_lead(object_id: str, *, name: str, contact: str, role: str, source: str) -> dict:
    now = time.time()
    lead_id = new_id("l")
    execute(
        """INSERT INTO leads (id, object_id, name, contact, role, source, status, consent_at, created_at)
           VALUES (?, ?, ?, ?, ?, ?, 'new', ?, ?)""",
        (lead_id, object_id, name, contact, role, source, now, now),
    )
    return query_one("SELECT * FROM leads WHERE id = ?", (lead_id,))


def list_leads(user_id: int) -> list[dict]:
    return query(
        """SELECT l.* FROM leads l JOIN objects o ON o.id = l.object_id
           WHERE o.user_id = ? AND o.deleted_at IS NULL ORDER BY l.created_at DESC""",
        (user_id,),
    )


def update_lead_status(lead_id: str, user_id: int, status: str) -> dict | None:
    cur = execute(
        """UPDATE leads SET status = ? WHERE id = ?
           AND object_id IN (SELECT id FROM objects WHERE user_id = ? AND deleted_at IS NULL)""",
        (status, lead_id, user_id),
    )
    if cur.rowcount == 0:
        return None
    return query_one("SELECT * FROM leads WHERE id = ?", (lead_id,))


def lead_counts_by_object(user_id: int) -> dict[str, int]:
    rows = query(
        """SELECT l.object_id, COUNT(*) AS n FROM leads l JOIN objects o ON o.id = l.object_id
           WHERE o.user_id = ? AND o.deleted_at IS NULL GROUP BY l.object_id""",
        (user_id,),
    )
    return {r["object_id"]: r["n"] for r in rows}


# --- views / chat ---


def add_view(object_id: str) -> None:
    execute("INSERT INTO object_views (object_id, created_at) VALUES (?, ?)", (object_id, time.time()))


def count_views(user_id: int, since: float, until: float) -> int:
    row = query_one(
        """SELECT COUNT(*) AS n FROM object_views v JOIN objects o ON o.id = v.object_id
           WHERE o.user_id = ? AND o.deleted_at IS NULL AND v.created_at >= ? AND v.created_at < ?""",
        (user_id, since, until),
    )
    return row["n"] if row else 0


def add_chat_message(object_id: str, question: str, normalized: str, answered_by: str) -> None:
    execute(
        "INSERT INTO chat_messages (object_id, question, normalized, answered_by, created_at) VALUES (?, ?, ?, ?, ?)",
        (object_id, question, normalized, answered_by, time.time()),
    )


def top_chat_questions(user_id: int, limit: int = 5) -> list[dict]:
    return query(
        """SELECT normalized, MIN(question) AS text, COUNT(*) AS n FROM chat_messages c
           JOIN objects o ON o.id = c.object_id WHERE o.user_id = ? AND o.deleted_at IS NULL
           GROUP BY normalized ORDER BY n DESC, MAX(c.created_at) DESC LIMIT ?""",
        (user_id, limit),
    )


# --- telegram ---


def get_telegram_link(user_id: int) -> dict | None:
    return query_one("SELECT * FROM telegram_links WHERE user_id = ?", (user_id,))


def set_telegram_link_code(user_id: int, code: str) -> None:
    execute(
        """INSERT INTO telegram_links (user_id, link_code, code_created_at) VALUES (?, ?, ?)
           ON CONFLICT(user_id) DO UPDATE SET link_code = excluded.link_code,
               code_created_at = excluded.code_created_at""",
        (user_id, code, time.time()),
    )


def complete_telegram_link(code: str, chat_id: int, tg_username: str | None, max_age_s: float) -> int | None:
    row = query_one("SELECT user_id, code_created_at FROM telegram_links WHERE link_code = ?", (code,))
    if not row or time.time() - (row["code_created_at"] or 0) > max_age_s:
        return None
    execute(
        """UPDATE telegram_links SET chat_id = ?, tg_username = ?, linked_at = ?, link_code = NULL
           WHERE user_id = ?""",
        (chat_id, tg_username, time.time(), row["user_id"]),
    )
    return row["user_id"]


def delete_telegram_link(user_id: int) -> None:
    execute("DELETE FROM telegram_links WHERE user_id = ?", (user_id,))


def get_object_owner_chat(object_id: str) -> int | None:
    row = query_one(
        """SELECT t.chat_id FROM telegram_links t JOIN objects o ON o.user_id = t.user_id
           WHERE o.id = ? AND o.deleted_at IS NULL AND t.chat_id IS NOT NULL""",
        (object_id,),
    )
    return row["chat_id"] if row else None


def as_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


# --- photos ---


def list_photos(object_id: str) -> list[dict]:
    return query("SELECT id, position FROM object_photos WHERE object_id = ? ORDER BY position", (object_id,))


def replace_photos(object_id: str, keep_ids: list[str], new_photos: list[tuple[str, bytes]]) -> None:
    """Итоговый порядок: сначала оставленные (в порядке keep_ids), затем новые. Остальные удаляются."""
    with connect() as conn:
        placeholders = ",".join("?" * len(keep_ids)) or "''"
        conn.execute(
            f"DELETE FROM object_photos WHERE object_id = ? AND id NOT IN ({placeholders})", (object_id, *keep_ids)
        )
        for pos, pid in enumerate(keep_ids):
            conn.execute("UPDATE object_photos SET position = ? WHERE id = ? AND object_id = ?", (pos, pid, object_id))
        now = time.time()
        for i, (mime, data) in enumerate(new_photos):
            conn.execute(
                "INSERT INTO object_photos (id, object_id, position, mime, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (new_id("p") + secrets.token_hex(4), object_id, len(keep_ids) + i, mime, data, now),
            )


def get_photo(photo_id: str) -> dict | None:
    """Фото видно, только пока объект не удалён (сама ссылка неугадываемая)."""
    return query_one(
        """SELECT p.mime, p.data FROM object_photos p JOIN objects o ON o.id = p.object_id
           WHERE p.id = ? AND o.deleted_at IS NULL""",
        (photo_id,),
    )
