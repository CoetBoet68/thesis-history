from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    db_host: str = os.getenv("DB_HOST", "127.0.0.1")
    db_port: int = int(os.getenv("DB_PORT", "5432"))
    db_name: str = os.getenv("DB_NAME", "assistant_db")
    db_user: str = os.getenv("DB_USER", "admin")
    db_password: str = os.getenv("DB_PASSWORD", "password")

    basic_auth_user: str = os.getenv("BASIC_AUTH_USER", "thesis")
    basic_auth_password: str = os.getenv("BASIC_AUTH_PASSWORD", "change_me")

    app_name: str = os.getenv("APP_NAME", "chat-history-service")

    @property
    def database_url(self) -> str:
        # If you have crazy characters in password, URL-encode it.
        return (
            f"postgresql+psycopg2://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


settings = Settings()
