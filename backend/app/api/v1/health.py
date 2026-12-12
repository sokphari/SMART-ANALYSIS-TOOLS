from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.core.database import database_is_ready
from app.core.redis import redis_is_ready

router = APIRouter(tags=["system"])


@router.get("/health")
async def health():
    return {"status": "ok", "service": get_settings().app_name}


@router.get("/ready")
async def ready(response: Response):
    database, redis = await database_is_ready(), await redis_is_ready()
    services = {"database": "healthy" if database else "unavailable", "redis": "healthy" if redis else "unavailable"}
    is_ready = database and redis
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ready" if is_ready else "not_ready", "services": services}
