"""Демо-данные для показа: тот же набор, что в моках frontend-v2/lib/mocks.ts (офис на Тверской,
эко-отель в Карелии, квартира в Петербурге, черновик дома) плюс 11 заявок и вопросы из чата.

    python seed_demo.py              # создать демо-аккаунт и данные, посчитать окружение и тексты ИИ
    python seed_demo.py --offline    # без сети: без окружения и текстов модели
    python seed_demo.py --reset      # удалить демо-аккаунт со всеми данными и создать заново

Вход: demo@kadastrio.ru / 12345678 (этот пароль уже подставлен в форму входа Паши).
ТОЛЬКО для локального показа: пароль известен всем, кто читает этот файл.
"""

import asyncio
import random
import sys
import time

from app import auth, db, jobs
from app.services import chat as chat_svc

DEMO_EMAIL = "demo@kadastrio.ru"
DEMO_PASSWORD = "12345678"

OBJECTS = [
    ("office-tverskaya", "commercial", "published", {
        "address": "Москва, ул. Тверская, 18", "area": "120", "price": "18 500 000",
        "cadastral": "77:01:0001064:1180", "premisesKind": "Офис", "power": "40", "noi": "260 000",
        "tenants": "Есть арендатор, договор действует", "tax": "Юрлицо, НДС", "hasEgrn": False, "photos": "4",
    }),
    ("hotel-sosnovy-bor", "investment", "published", {
        "address": "Республика Карелия, Сортавала", "area": "38", "price": "4 200 000",
        "format": "Эко-отель / экопарк", "stage": "Готово",
        "raise": "Продажа 12 апарт-номеров для финансирования второй очереди", "management": "Пул сдачи в аренду",
        "hasEgrn": True, "photos": "14",
    }),
    ("flat-spb-78", "private", "review", {
        "address": "Санкт-Петербург, Московский пр., 171", "area": "78", "price": "14 900 000",
        "floors": "5/9", "owners": "2", "matcap": True, "hasEgrn": True, "photos": "9",
    }),
    ("house-12", "private", "draft", {"address": "Московская обл., Истра", "area": "140"}),
]

# (имя, контакт, роль, объект, дней назад, статус, источник)
LEADS = [
    ("Игорь М.", "+7 (916) 555-24-18", "Инвестор", "office-tverskaya", 0, "new", "page"),
    ("Марина К.", "@marina_k", "Покупатель", "hotel-sosnovy-bor", 0, "new", "telegram"),
    ("ООО «Вектор»", "+7 (495) 555-70-01", "Агент", "office-tverskaya", 1, "new", "link"),
    ("Сергей Л.", "+7 (903) 555-55-12", "Инвестор", "office-tverskaya", 1, "work", "page"),
    ("Елена Т.", "+7 (921) 555-80-40", "Инвестор", "hotel-sosnovy-bor", 3, "closed", "social"),
    ("Дмитрий П.", "+7 (926) 555-31-07", "Покупатель", "office-tverskaya", 3, "work", "page"),
    ("Ольга Н.", "@olga_n1", "Инвестор", "hotel-sosnovy-bor", 4, "work", "telegram"),
    ("ИП Рябов", "+7 (812) 555-44-63", "Агент", "hotel-sosnovy-bor", 4, "work", "link"),
    ("Павел Е.", "+7 (905) 555-19-76", "Покупатель", "hotel-sosnovy-bor", 5, "work", "social"),
    ("Наталья С.", "+7 (960) 555-02-58", "Покупатель", "office-tverskaya", 6, "closed", "page"),
    ("Андрей Г.", "@andrey_g", "Покупатель", "office-tverskaya", 6, "closed", "page"),
]

QUESTIONS = [
    ("Какие налоги при покупке", 5, "office-tverskaya"),
    ("Можно ли посмотреть объект в выходные", 3, "hotel-sosnovy-bor"),
    ("Есть ли выписка ЕГРН", 3, "office-tverskaya"),
]


def reset() -> None:
    user = db.get_user_by_email(DEMO_EMAIL)
    if not user:
        return
    for obj in db.list_objects(user["id"]):
        db.delete_object(obj["id"], user["id"])
    db.delete_telegram_link(user["id"])
    db.execute("DELETE FROM users WHERE id = ?", (user["id"],))


def seed(offline: bool) -> None:
    db.init_db()
    if "--reset" in sys.argv:
        reset()
    if db.get_user_by_email(DEMO_EMAIL):
        print(f"Демо-аккаунт {DEMO_EMAIL} уже есть. Чтобы пересоздать: python seed_demo.py --reset")
        return
    user_id = db.create_user(DEMO_EMAIL, auth.hash_password(DEMO_PASSWORD), "Анна Петрова")
    now = time.time()
    for i, (obj_id, obj_type, status, values) in enumerate(OBJECTS):
        db.create_object(user_id, obj_type, status, values, 4, obj_id=obj_id)
        db.execute("UPDATE objects SET created_at = ?, updated_at = ? WHERE id = ?",
                   (now - (20 - i * 5) * 86400, now - i * 3600, obj_id))
    for name, contact, role, obj_id, days, status, source in LEADS:
        lead = db.create_lead(obj_id, name=name, contact=contact, role=role, source=source)
        ts = now - days * 86400 - random.randint(600, 6 * 3600)
        db.execute("UPDATE leads SET status = ?, created_at = ?, consent_at = ? WHERE id = ?", (status, ts, ts, lead["id"]))
    for text, count, obj_id in QUESTIONS:
        for _ in range(count):
            db.add_chat_message(obj_id, text, chat_svc.normalize(text), "fallback")
    for obj_id in ("office-tverskaya", "hotel-sosnovy-bor"):
        for _ in range(random.randint(40, 70)):
            db.execute("INSERT INTO object_views (object_id, created_at) VALUES (?, ?)",
                       (obj_id, now - random.uniform(0, 7 * 86400)))
    print(f"Демо-аккаунт: {DEMO_EMAIL} / {DEMO_PASSWORD}")

    if offline:
        print("--offline: окружение и тексты ИИ не считались (появятся при следующем сохранении объекта).")
        return
    for obj_id, _, status, _ in OBJECTS:
        if status == "draft":
            continue
        print(f"Считаю окружение и тексты для {obj_id} ...", flush=True)
        asyncio.run(jobs.process(obj_id))
        obj = db.get_object_any_owner(obj_id)
        print(f"  окружение: {obj['location_status']}, тексты ИИ: {obj['ai_status']}")


if __name__ == "__main__":
    seed(offline="--offline" in sys.argv)
