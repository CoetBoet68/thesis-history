from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy import inspect, text, Uuid
from sqlalchemy.engine import Engine
from starlette.responses import PlainTextResponse

from .config import settings
from .db import Base, engine
from .models import LEGACY_OWNER, OWNER_INDEX
from .routers import chats, messages


def initialize_schema(database: Engine) -> None:
    """Serialize startup DDL across replicas, preserving the existing chat IDs."""
    with database.begin() as conn:
        conn.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        conn.exec_driver_sql("SELECT pg_advisory_xact_lock(hashtext('thesis-history-schema'))")
        Base.metadata.create_all(bind=conn)

        # create_all only creates missing tables. Existing installations need
        # a constant default for prior rows and inserts from an older replica.
        columns = inspect(conn).get_columns("chats")
        owner = next((col for col in columns if col["name"] == "owner_id"), None)
        if owner is None:
            conn.execute(
                text("ALTER TABLE chats ADD COLUMN owner_id UUID NOT NULL DEFAULT :owner"),
                {"owner": str(LEGACY_OWNER)},
            )
        elif (
            owner["nullable"]
            or not isinstance(owner["type"], Uuid)
            or owner["default"] != f"'{LEGACY_OWNER}'::uuid"
        ):
            raise RuntimeError("Unexpected chats.owner_id schema")
        OWNER_INDEX.create(bind=conn, checkfirst=True)


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)

    @app.on_event("startup")
    def on_startup() -> None:
        initialize_schema(engine)

    @app.get("/healthz", include_in_schema=False)
    async def healthz():
        return PlainTextResponse("ok")

    app.include_router(chats.router)
    app.include_router(messages.router)

    return app


app = create_app()
