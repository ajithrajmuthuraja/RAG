from functools import lru_cache
from urllib.parse import urlsplit

from minio import Minio

from api.settings import get_settings


@lru_cache
def get_minio_client() -> Minio:
    settings = get_settings()
    endpoint = urlsplit(settings.minio_endpoint)
    if (
        endpoint.scheme not in {"http", "https"}
        or not endpoint.netloc
        or endpoint.path not in {"", "/"}
        or endpoint.query
        or endpoint.fragment
    ):
        raise ValueError("MINIO_ENDPOINT must be an HTTP(S) URL")

    return Minio(
        endpoint.netloc,
        access_key=settings.minio_root_user,
        secret_key=settings.minio_root_password.get_secret_value(),
        secure=endpoint.scheme == "https",
    )
