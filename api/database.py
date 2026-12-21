from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine

from api.settings import get_settings


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    database_url = URL.create(
        "postgresql+psycopg",
        username=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        host=settings.postgres_host,
        port=settings.postgres_port,
        database=settings.postgres_db,
    )
    return create_engine(database_url, pool_pre_ping=True)
