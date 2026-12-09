import asyncio
import time

from app import config, db
from app.services import telegram
from conftest import create_object, publish


def test_status_without_bot(owner):
    st = owner.get("/api/telegram").json()
    assert st["botConfigured"] is False and st["connected"] is False
    assert owner.post("/api/telegram/link").status_code == 503


def test_link_flow(owner, monkeypatch):
    monkeypatch.setattr(config, "TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setattr(config, "TELEGRAM_BOT_USERNAME", "kadastrio_bot")
    sent = []

    async def fake_send(chat_id, text):
        sent.append((chat_id, text))

    monkeypatch.setattr(telegram, "send", fake_send)

    link = owner.post("/api/telegram/link").json()
    assert link["url"].startswith("https://t.me/kadastrio_bot?start=")
    code = link["url"].split("start=")[1]

    asyncio.run(telegram.handle_update({"message": {"text": f"/start {code}", "chat": {"id": 42}, "from": {"username": "anna"}}}))
    st = owner.get("/api/telegram").json()
    assert st["connected"] and st["tgUsername"] == "@anna" and st["botUsername"] == "@kadastrio_bot"
    assert "Готово" in sent[-1][1]

    # код одноразовый
    asyncio.run(telegram.handle_update({"message": {"text": f"/start {code}", "chat": {"id": 99}}}))
    assert "устарела" in sent[-1][1]

    obj = create_object(owner)
    publish(owner, obj["id"])
    lead = {"name": "Игорь", "role": "Инвестор", "contact": "+7 (916) 123-45-67"}
    asyncio.run(telegram.notify_lead(obj["id"], "Офис, Тверская 18", lead))
    assert sent[-1][0] == 42 and "Игорь, инвестор" in sent[-1][1]

    assert owner.delete("/api/telegram").status_code == 204
    assert owner.get("/api/telegram").json()["connected"] is False


def test_expired_code(owner):
    uid = owner.get("/api/me").json() and db.get_user_by_email("anna@example.com")["id"]
    db.set_telegram_link_code(uid, "old")
    db.execute("UPDATE telegram_links SET code_created_at = ? WHERE user_id = ?", (time.time() - 2 * 3600, uid))
    assert db.complete_telegram_link("old", 1, None, telegram.LINK_CODE_TTL_S) is None


def test_bot_token_never_logged():
    """httpx на INFO пишет URL запроса, а в URL Telegram API — токен бота."""
    import logging

    from app import main  # noqa: F401 — настройка логов при импорте приложения

    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
    assert logging.getLogger("httpcore").getEffectiveLevel() >= logging.WARNING
