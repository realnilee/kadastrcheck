"""Простая аутентификация: email+пароль (аккаунты создаются вручную через
create_user.py, без публичной регистрации), сессия — JWT в httpOnly cookie."""

import time

import bcrypt
import jwt
from fastapi import HTTPException, Request

from . import config, db

SESSION_COOKIE_NAME = "session"
_JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_session_token(user_id: int) -> str:
    payload = {"user_id": user_id, "exp": time.time() + config.JWT_EXPIRE_HOURS * 3600}
    return jwt.encode(payload, config.JWT_SECRET, algorithm=_JWT_ALGORITHM)


def _decode_session_token(token: str) -> int:
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[_JWT_ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Сессия недействительна, войдите снова")
    return payload["user_id"]


async def get_current_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Не авторизован")
    user_id = _decode_session_token(token)
    user = db.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="Пользователь не найден")
    return user
