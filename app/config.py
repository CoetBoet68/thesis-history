from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value or not value.strip():
        raise RuntimeError(f"Missing required setting: {name}")
    return value


@dataclass(repr=False)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    basic_auth_user: str
    basic_auth_password: str
    app_name: str

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            db_host=_required("DB_HOST"),
            db_port=int(os.getenv("DB_PORT", "5432")),
            db_name=_required("DB_NAME"),
            db_user=_required("DB_USER"),
            db_password=_required("DB_PASSWORD"),
            basic_auth_user=_required("BASIC_AUTH_USER"),
            basic_auth_password=_required("BASIC_AUTH_PASSWORD"),
            app_name=os.getenv("APP_NAME", "chat-history-service"),
        )

    @property
    def database_url(self) -> URL:
        # Keep credentials separate from URL options. libpq reads PGSSLMODE and PGSSLROOTCERT.
        return URL.create(
            "postgresql+psycopg2",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


settings = Settings.from_env()
