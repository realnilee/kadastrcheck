from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from .. import auth, config, db

router = APIRouter()


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    email: str
    display_name: str


@router.post("/auth/login", response_model=UserOut)
async def login(req: LoginRequest, response: Response):
    user = db.get_user_by_email(req.email.strip().lower())
    if not user or not auth.verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")

    token = auth.create_session_token(user["id"])
    response.set_cookie(
        key=auth.SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=config.FRONTEND_ORIGIN.startswith("https://"),
        max_age=config.JWT_EXPIRE_HOURS * 3600,
    )
    return UserOut(email=user["email"], display_name=user["display_name"])


@router.post("/auth/logout")
async def logout(response: Response):
    response.delete_cookie(auth.SESSION_COOKIE_NAME)
    return {"status": "ok"}


@router.get("/auth/me", response_model=UserOut)
async def me(user: dict = Depends(auth.get_current_user)):
    return UserOut(email=user["email"], display_name=user["display_name"])
