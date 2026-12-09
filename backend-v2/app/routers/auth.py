import re

from fastapi import APIRouter, Depends, Response

from .. import auth, config, db, schemas
from ..errors import ApiError

router = APIRouter()

_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def current_user_out(user: dict) -> schemas.CurrentUser:
    name = user["name"].strip()
    parts = name.split()
    initials = "".join(p[0] for p in parts[:2]).upper() or "?"
    return schemas.CurrentUser(
        name=name,
        first_name=parts[0] if parts else name,
        initials=initials,
        role=user["role"],
        plan=user["plan"],
        email=user["email"],
    )


@router.post("/auth/login", response_model=schemas.CurrentUser)
async def login(req: schemas.LoginRequest, response: Response):
    user = db.get_user_by_email(req.email.strip().lower())
    if not user or not auth.verify_password(req.password, user["password_hash"]):
        raise ApiError(401, "invalid_credentials", "Неверная почта или пароль")
    auth.set_session_cookie(response, user["id"])
    return current_user_out(user)


@router.post("/auth/register", response_model=schemas.CurrentUser, status_code=201)
async def register(req: schemas.RegisterRequest, response: Response):
    if not config.ALLOW_REGISTRATION:
        raise ApiError(403, "registration_closed", "Регистрация закрыта, аккаунты выдаёт администратор")
    email = req.email.strip().lower()
    if not _EMAIL.match(email):
        raise ApiError(422, "validation", "Проверьте почту", {"email": "Неверный адрес почты"})
    if db.get_user_by_email(email):
        raise ApiError(409, "email_taken", "Аккаунт с такой почтой уже есть — войдите")
    user_id = db.create_user(email, auth.hash_password(req.password), req.name.strip(), role=req.role)
    auth.set_session_cookie(response, user_id)
    return current_user_out(db.get_user_by_id(user_id))


@router.post("/auth/logout", status_code=204)
async def logout(response: Response):
    auth.clear_session_cookie(response)
    response.status_code = 204
    return response


@router.get("/me", response_model=schemas.CurrentUser)
async def me(user: dict = Depends(auth.get_current_user)):
    return current_user_out(user)


@router.get("/auth/me")
async def me_compat(user: dict = Depends(auth.get_current_user)):
    """Тот же профиль плюс display_name — в формате старого backend/, под который написан
    первый вариант frontend-v2/lib/api.ts. Новый код пусть читает GET /api/me."""
    out = current_user_out(user).model_dump(by_alias=True)
    out["display_name"] = out["name"]
    return out
