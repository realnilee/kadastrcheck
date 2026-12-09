"""Уведомления владельцу в Telegram (план MVP: бот из BotFather, привязка по ссылке, long polling).

Long polling, а не вебхук: бэкенд сам опрашивает Telegram, публичный адрес не нужен — работает
с локальной машины. Привязка: владелец нажимает «Подключить», получает ссылку
t.me/<бот>?start=<одноразовый код>, бот видит /start <код> и запоминает chat_id.

Без TELEGRAM_BOT_TOKEN всё выключено: GET /api/telegram отвечает botConfigured=false.
В РФ api.telegram.org может быть недоступен без VPN — ошибки сети только логируются,
на заявки и остальной API они не влияют.
"""

import asyncio
import logging
import secrets

import httpx

from .. import config, db

log = logging.getLogger("kadastrio.telegram")

LINK_CODE_TTL_S = 60 * 60
_API = "https://api.telegram.org/bot{token}/{method}"


class TelegramError(Exception):
    pass


def configured() -> bool:
    return bool(config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_BOT_USERNAME)


async def _call(method: str, payload: dict, timeout: float = 15) -> dict:
    url = _API.format(token=config.TELEGRAM_BOT_TOKEN, method=method)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload)
    except httpx.HTTPError as e:
        raise TelegramError(f"Telegram недоступен: {type(e).__name__}") from e
    data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
    if not data.get("ok"):
        raise TelegramError(f"Telegram вернул ошибку: {data.get('description') or resp.status_code}")
    return data


async def send(chat_id: int, text: str) -> None:
    await _call("sendMessage", {"chat_id": chat_id, "text": text, "disable_web_page_preview": True})


def new_link_code(user_id: int) -> str:
    code = secrets.token_urlsafe(12)
    db.set_telegram_link_code(user_id, code)
    return code


def link_url(code: str) -> str:
    return f"https://t.me/{config.TELEGRAM_BOT_USERNAME}?start={code}"


async def handle_update(update: dict) -> None:
    message = update.get("message") or {}
    text = (message.get("text") or "").strip()
    chat = message.get("chat") or {}
    if not text.startswith("/start") or "id" not in chat:
        return
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        await send(chat["id"], "Чтобы получать уведомления о заявках, нажмите «Подключить Telegram» в кабинете КадастрИО.")
        return
    user_id = db.complete_telegram_link(
        parts[1].strip(), chat["id"], (message.get("from") or {}).get("username"), LINK_CODE_TTL_S
    )
    if user_id:
        await send(chat["id"], "Готово! Сюда будут приходить новые заявки по вашим объектам.")
    else:
        await send(chat["id"], "Ссылка устарела. Нажмите «Подключить Telegram» в кабинете ещё раз.")


async def poll_forever() -> None:
    offset = 0
    backoff = 5
    while True:
        try:
            data = await _call("getUpdates", {"offset": offset, "timeout": 25}, timeout=35)
            backoff = 5
            for update in data.get("result", []):
                offset = max(offset, update["update_id"] + 1)
                try:
                    await handle_update(update)
                except TelegramError as e:
                    log.warning("Не удалось ответить в Telegram: %s", e)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # сеть, блокировка, неверный токен — не роняем сервер
            log.warning("Опрос Telegram не удался (%s), повтор через %s с", e, backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 300)


def lead_message(object_title: str, lead: dict) -> str:
    return (
        "Новая заявка\n"
        f"{object_title}\n"
        f"{lead['name']}, {lead['role'].lower()}\n"
        f"{lead['contact']}\n"
        f"Все заявки: {config.PUBLIC_BASE_URL}/leads"
    )


async def notify_lead(object_id: str, object_title: str, lead: dict) -> None:
    if not configured():
        return
    chat_id = db.get_object_owner_chat(object_id)
    if not chat_id:
        return
    try:
        await send(chat_id, lead_message(object_title, lead))
    except TelegramError as e:
        log.warning("Уведомление о заявке не отправлено: %s", e)
