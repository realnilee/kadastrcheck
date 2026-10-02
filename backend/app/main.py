from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, db
from .routers import analyze, meta

app = FastAPI(title="Location Analyzer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup():
    db.init_db()


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(analyze.router, prefix="/api")
app.include_router(meta.router, prefix="/api")
