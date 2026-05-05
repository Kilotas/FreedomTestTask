import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.cache.factory import close_cache, init_cache
from app.config import get_settings
from app.core.circuit_breaker import CircuitBreakerOpenError
from app.core.exceptions import AppException, ServiceUnavailableError
from app.core.logging_config import setup_logging
from app.db.base import dispose_engine
from app.api.v1.router import router
from app.core.limiter import limiter
from app.messaging.publisher import RabbitMQPublisher

logger = logging.getLogger(__name__)

_SHUTDOWN_TIMEOUT = 30.0
_settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()

    use_redis = _settings.cache_backend == "redis"
    init_cache(use_redis=use_redis, redis_url=_settings.redis_url)
    logger.info("Cache: %s", "Redis (L1+L2)" if use_redis else "In-Memory (L1)")

    publisher = RabbitMQPublisher(
        url=_settings.rabbitmq_url,
        queue_name=_settings.rabbitmq_notes_queue,
        timeout=_settings.rabbitmq_reply_timeout,
    )
    await publisher.connect()

    app.state.publisher = publisher
    logger.info("Application started")

    yield

    # ── Graceful shutdown ──────────────────────────────────────────────────────
    logger.info("Shutting down... (timeout=%.0fs)", _SHUTDOWN_TIMEOUT)

    async def _cleanup() -> None:
        await publisher.close()
        await close_cache()
        await dispose_engine()

    try:
        await asyncio.wait_for(_cleanup(), timeout=_SHUTDOWN_TIMEOUT)
        logger.info("Application stopped gracefully")
    except asyncio.TimeoutError:
        logger.warning("Shutdown timeout exceeded, forcing stop")


app = FastAPI(
    title="Notes Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.include_router(router)


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(CircuitBreakerOpenError)
async def circuit_breaker_handler(request: Request, exc: CircuitBreakerOpenError) -> JSONResponse:
    svc_err = ServiceUnavailableError()
    return JSONResponse(
        status_code=svc_err.status_code,
        content={"detail": svc_err.detail},
        headers={"Retry-After": "30"},
    )
