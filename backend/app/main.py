from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, db
from .routers import analyze, auth, comparisons, meta, scoring_profiles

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


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(auth.router, prefix="/api")
app.include_router(analyze.router, prefix="/api")
app.include_router(meta.router, prefix="/api")
app.include_router(scoring_profiles.router, prefix="/api")
app.include_router(comparisons.router, prefix="/api")
