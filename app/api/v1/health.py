import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.cache.factory import get_cache_service
from app.db.base import engine

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", status_code=status.HTTP_200_OK)
async def liveness() -> dict:
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


@router.get("/ready")
async def readiness(request: Request) -> JSONResponse:
    checks: dict[str, str] = {}
    ok = True

    # Database
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        logger.error("DB health check failed: %s", e)
        checks["database"] = "unavailable"
        ok = False

    # RabbitMQ + Circuit Breaker
    try:
        publisher = getattr(request.app.state, "publisher", None)
        if publisher and hasattr(publisher, "_connection") and not publisher._connection.is_closed:
            cb_state = publisher.circuit_breaker_state.value
            checks["rabbitmq"] = "ok"
            checks["circuit_breaker"] = cb_state
            if cb_state == "open":
                ok = False
        else:
            checks["rabbitmq"] = "unavailable"
            checks["circuit_breaker"] = "unknown"
            ok = False
    except Exception as e:
        logger.error("RabbitMQ health check failed: %s", e)
        checks["rabbitmq"] = "unavailable"
        checks["circuit_breaker"] = "unknown"
        ok = False

    # Cache
    try:
        cache = get_cache_service()
        await cache.set("_health", "1", ttl=5)
        val = await cache.get("_health")
        checks["cache"] = "ok" if val == "1" else "unavailable"
        if val != "1":
            ok = False
    except Exception as e:
        logger.error("Cache health check failed: %s", e)
        checks["cache"] = "unavailable"
        ok = False

    http_status = status.HTTP_200_OK if ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(
        status_code=http_status,
        content={"status": "ok" if ok else "degraded", "checks": checks},
    )
