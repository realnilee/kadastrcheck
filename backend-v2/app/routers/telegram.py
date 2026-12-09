from fastapi import APIRouter, Depends, Response

from .. import auth, config, db, schemas
from ..errors import ApiError
from ..services import formatting as fmt
from ..services import telegram as tg

router = APIRouter()


def _status(user_id: int) -> schemas.TelegramStatus:
    link = db.get_telegram_link(user_id)
    connected = bool(link and link["chat_id"])
    return schemas.TelegramStatus(
        bot_configured=tg.configured(),
        connected=connected,
        bot_username=f"@{config.TELEGRAM_BOT_USERNAME}" if config.TELEGRAM_BOT_USERNAME else None,
        tg_username=f"@{link['tg_username']}" if connected and link["tg_username"] else None,
        linked_at=fmt.iso(link["linked_at"]) if connected else None,
    )


@router.get("/telegram", response_model=schemas.TelegramStatus)
async def telegram_status(user: dict = Depends(auth.get_current_user)):
    return _status(user["id"])


@router.post("/telegram/link", response_model=schemas.TelegramLink)
async def telegram_link(user: dict = Depends(auth.get_current_user)):
    if not tg.configured():
        raise ApiError(503, "telegram_not_configured", "Бот не настроен: задайте TELEGRAM_BOT_TOKEN и TELEGRAM_BOT_USERNAME в backend-v2/.env")
    code = tg.new_link_code(user["id"])
    return schemas.TelegramLink(url=tg.link_url(code), expires_in_sec=tg.LINK_CODE_TTL_S)


@router.delete("/telegram", status_code=204)
async def telegram_unlink(user: dict = Depends(auth.get_current_user)):
    db.delete_telegram_link(user["id"])
    return Response(status_code=204)


@router.post("/telegram/test", status_code=204)
async def telegram_test(user: dict = Depends(auth.get_current_user)):
    link = db.get_telegram_link(user["id"])
    if not tg.configured() or not link or not link["chat_id"]:
        raise ApiError(409, "telegram_not_connected", "Сначала подключите Telegram")
    try:
        await tg.send(link["chat_id"], "Тестовое сообщение КадастрИО: уведомления о заявках работают.")
    except tg.TelegramError as e:
        raise ApiError(502, "telegram_unavailable", f"{e}. В РФ для Telegram может понадобиться VPN на машине с бэкендом.")
    return Response(status_code=204)
