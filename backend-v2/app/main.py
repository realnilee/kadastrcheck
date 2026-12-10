"""КадастрИО — бэкенд для frontend-v2 (ИИ-менеджер по продаже недвижимости).
Запуск: uvicorn app.main:app --reload --port 8001 (из папки backend-v2)."""

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, db, errors, jobs
from .routers import assistant, auth, geo, leads, meta, objects, public, telegram
from .services import knowledge
from .services import telegram as tg

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("kadastrio")
# httpx на уровне INFO пишет полный адрес каждого запроса, а в адресе Telegram API — токен бота
# (https://api.telegram.org/bot<токен>/...). Такие строки не должны попадать в логи.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def _check_startup() -> None:
    is_local = "localhost" in config.FRONTEND_ORIGIN or "127.0.0.1" in config.FRONTEND_ORIGIN
    if config.JWT_SECRET == config.INSECURE_DEFAULT_JWT_SECRET:
        if not is_local:
            raise RuntimeError(
                "JWT_SECRET дефолтный, а FRONTEND_ORIGIN не localhost — отказываюсь запускаться. "
                'Сгенерируй секрет: python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        log.warning("JWT_SECRET дефолтный — нормально только для локальной разработки.")
    log.info("LLM: %s (%s)", config.LLM_PROVIDER,
             config.OLLAMA_MODEL if config.LLM_PROVIDER == "ollama" else config.ANTHROPIC_MODEL)
    if config.LLM_PROVIDER == "anthropic" and not config.ANTHROPIC_API_KEY:
        log.warning("LLM_PROVIDER=anthropic, но ANTHROPIC_API_KEY пуст — тексты ИИ будут шаблонными.")
    log.info("База знаний: %s записей", len(knowledge.load()))  # падает сразу, если YAML с ошибкой
    log.info("Telegram: %s", "включён" if tg.configured() else "выключен (нет TELEGRAM_BOT_TOKEN)")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    _check_startup()
    poller = None
    if config.BACKGROUND_JOBS:
        jobs.recover_after_restart()
        if tg.configured():
            poller = asyncio.create_task(tg.poll_forever())
    yield
    if poller:
        poller.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await poller


app = FastAPI(title="KadastrIO API", version="0.2.0", lifespan=lifespan)
errors.install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True,
)


@app.get("/health")
async def health():
    return {"status": "ok"}


for r in (auth.router, geo.router, objects.router, public.router, leads.router, telegram.router, assistant.router, meta.router):
    app.include_router(r, prefix="/api")
