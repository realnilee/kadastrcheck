"""Вход по email и паролю, сессия — JWT в httpOnly cookie (как в старом backend/auth.py)."""

import time

import bcrypt
import jwt
from fastapi import Request, Response

from . import config, db
from .errors import ApiError

_JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_session_token(user_id: int) -> str:
    payload = {"user_id": user_id, "exp": time.time() + config.JWT_EXPIRE_HOURS * 3600}
    return jwt.encode(payload, config.JWT_SECRET, algorithm=_JWT_ALGORITHM)


def set_session_cookie(response: Response, user_id: int) -> None:
    response.set_cookie(
        key=config.SESSION_COOKIE_NAME,
        value=create_session_token(user_id),
        httponly=True,
        samesite="lax",
        secure=config.SECURE_COOKIES,
        max_age=config.JWT_EXPIRE_HOURS * 3600,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(config.SESSION_COOKIE_NAME, path="/")


async def get_current_user(request: Request) -> dict:
    token = request.cookies.get(config.SESSION_COOKIE_NAME)
    if not token:
        raise ApiError(401, "unauthorized", "Войдите в кабинет")
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[_JWT_ALGORITHM])
    except jwt.PyJWTError:
        raise ApiError(401, "session_expired", "Сессия истекла, войдите снова")
    user = db.get_user_by_id(payload.get("user_id"))
    if not user:
        raise ApiError(401, "unauthorized", "Пользователь не найден")
    return user
