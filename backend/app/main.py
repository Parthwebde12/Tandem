import asyncio
from contextlib import asynccontextmanager

import socketio
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.realtime import set_event_loop, sio
from app.routers import auth, items


@asynccontextmanager
async def lifespan(_app: FastAPI):
    set_event_loop(asyncio.get_running_loop())
    try:
        yield
    finally:
        set_event_loop(None)


app = FastAPI(
    title="Tandem",
    description="Internal operations work-item tracker with teams, roles, audit history and safe concurrent updates.",
    lifespan=lifespan,
)
cors_origins = [
    origin.strip().rstrip("/")
    for origin in settings.cors_origins.split(",")
    if origin.strip()
]
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    )

app.include_router(auth.router)
app.include_router(items.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


socket_app = socketio.ASGIApp(sio, other_asgi_app=app)