from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "approval-service"
    database_url: str = "sqlite:///./approval.db"

    cors_origins: list = ["http://localhost:5173", "http://localhost:3000", "http://localhost"]


settings = Settings()

BASE_DIR = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = BASE_DIR / "migrations"
