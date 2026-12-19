from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str
    app_env: str
    api_port: int
    postgres_host: str
    postgres_port: int
    postgres_db: str
    postgres_user: str
    postgres_password: SecretStr
    redis_host: str
    redis_port: int
    minio_endpoint: str
    minio_root_user: str
    minio_root_password: SecretStr


@lru_cache
def get_settings() -> Settings:
    return Settings()
