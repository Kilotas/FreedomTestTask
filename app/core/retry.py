import asyncio
import logging
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")
logger = logging.getLogger(__name__)


async def retry_with_backoff(
    func: Callable[[], Awaitable[T]],
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    exceptions: tuple[type[Exception], ...] = (Exception,),
) -> T:
    last_exc: Exception | None = None

    for attempt in range(max_retries):
        try:
            return await func()
        except exceptions as e:
            last_exc = e
            if attempt == max_retries - 1:
                raise
            delay = min(base_delay * (exponential_base ** attempt), max_delay)
            logger.warning(
                "Retry %d/%d after error: %s (delay=%.1fs)",
                attempt + 1,
                max_retries,
                e,
                delay,
            )
            await asyncio.sleep(delay)

    raise last_exc  # type: ignore[misc]
