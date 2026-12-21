from functools import lru_cache

from pydantic import Field, SecretStr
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
    minio_bucket: str
    minio_root_user: str
    minio_root_password: SecretStr
    upload_allowed_extensions: str
    upload_max_size_mib: int = Field(gt=0)

    @property
    def allowed_upload_extensions(self) -> frozenset[str]:
        return frozenset(
            f".{extension.strip().lower().lstrip('.')}"
            for extension in self.upload_allowed_extensions.split(",")
            if extension.strip()
        )

    @property
    def max_upload_size_bytes(self) -> int:
        return self.upload_max_size_mib * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
