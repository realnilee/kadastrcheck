"""Единый формат ошибок из API_CONTRACT.md: { "error": "код", "message": "текст для показа", "detail": тот же текст }.
Для ошибок проверки полей добавляется "fields": { ключ_поля: текст }."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: dict[str, str] | None = None):
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields


def _body(code: str, message: str, fields: dict[str, str] | None = None) -> dict:
    # detail дублирует message: фронтенд (lib/api.ts) читает ошибки в формате старого backend/ — {"detail": "..."}
    body = {"error": code, "message": message, "detail": message}
    if fields:
        body["fields"] = fields
    return body


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content=_body(exc.code, exc.message, exc.fields))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError):
        fields = {}
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            fields[".".join(loc) or "body"] = err.get("msg", "Неверное значение")
        return JSONResponse(status_code=422, content=_body("validation", "Проверьте введённые данные", fields))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        message = exc.detail if isinstance(exc.detail, str) else "Ошибка запроса"
        if exc.status_code == 404 and message == "Not Found":
            message = "Не найдено"
        return JSONResponse(status_code=exc.status_code, content=_body(code, message))
