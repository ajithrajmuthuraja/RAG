from fastapi import FastAPI

from api.documents import router as documents_router
from api.settings import get_settings


settings = get_settings()
app = FastAPI(title=settings.app_name)
app.include_router(documents_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "OK"}