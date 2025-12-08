from __future__ import annotations

from fastapi import FastAPI

from .config import settings
from .db import Base, engine
from .routers import chats, messages


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)

    @app.on_event("startup")
    def on_startup() -> None:
        Base.metadata.create_all(bind=engine)

    app.include_router(chats.router)
    app.include_router(messages.router)

    return app


app = create_app()
