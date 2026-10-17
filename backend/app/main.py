from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, db
from .routers import analyze, auth, candidate_points, comparisons, geocoding, meta, scoring_profiles

app = FastAPI(title="Location Analyzer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_methods=["*"],
    allow_headers=["*"],
    # Сессия передаётся httpOnly cookie, а не заголовком — браузер шлёт её только
    # если fetch() вызван с credentials: "include" И сервер разрешает credentials.
    allow_credentials=True,
)


@app.on_event("startup")
async def on_startup():
    db.init_db()

    # Громкая защита от двух реальных способов случайно потерять деньги/безопасность:
    # 1) остаться на дефолтном (публично известном — он прямо в .env.example) JWT-секрете
    #    при развёртывании не на localhost — тогда кто угодно может подделать сессию;
    # 2) незаметно получить LLM_PROVIDER=anthropic (платный API) вместо ollama.
    is_local = "localhost" in config.FRONTEND_ORIGIN or "127.0.0.1" in config.FRONTEND_ORIGIN
    if config.JWT_SECRET == config.INSECURE_DEFAULT_JWT_SECRET and not is_local:
        raise RuntimeError(
            "JWT_SECRET всё ещё дефолтный (dev-insecure-secret-change-me), а FRONTEND_ORIGIN "
            f"({config.FRONTEND_ORIGIN}) не похож на localhost — отказываюсь запускаться. "
            "Сгенерируй случайный секрет: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )
    if config.JWT_SECRET == config.INSECURE_DEFAULT_JWT_SECRET:
        print("[ВНИМАНИЕ] JWT_SECRET дефолтный — это нормально только для локальной разработки.")

    print(f"[LLM] Провайдер: {config.LLM_PROVIDER}" + (" (Ollama, бесплатно)" if config.LLM_PROVIDER == "ollama" else ""))
    if config.LLM_PROVIDER == "anthropic" and not config.ANTHROPIC_API_KEY:
        print("[ВНИМАНИЕ] LLM_PROVIDER=anthropic, но ANTHROPIC_API_KEY пуст — AI-резюме будут падать с ошибкой.")


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api")
app.include_router(analyze.router, prefix="/api")
app.include_router(meta.router, prefix="/api")
app.include_router(scoring_profiles.router, prefix="/api")
app.include_router(comparisons.router, prefix="/api")
app.include_router(candidate_points.router, prefix="/api")
app.include_router(geocoding.router, prefix="/api")
