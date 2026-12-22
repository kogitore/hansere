import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg:///supply_chain"
    test_database_url: str = "postgresql+psycopg:///supply_chain_test"
    session_cookie_secure: bool = True
    hansere_demo_login: bool = False
    login_failure_window_seconds: int = 900
    login_failures_per_source: int = 20
    login_failures_per_account: int = 5
    demo_logins_per_source: int = 20


def get_settings() -> Settings:
    if os.environ.get("HANSERE_IGNORE_ENV_FILE") == "1":
        return Settings(_env_file=None)
    return Settings()
