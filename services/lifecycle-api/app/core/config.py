from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "LifecycleOS API"
    app_version: str = "0.1.0"
    database_url: str = "postgresql+asyncpg://lifecycle:lifecycle@localhost:5432/lifecycle_os"
    artifact_storage_path: str = "./data/artifacts"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000"]
    block_approval_on_critical_risk: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
