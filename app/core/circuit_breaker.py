
import asyncio
import logging
import time
from enum import Enum
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")
logger = logging.getLogger(__name__)


class CircuitBreakerState(str, Enum):
    CLOSED = "closed"        # нормальная работа
    OPEN = "open"            # сбой — запросы отклоняются сразу
    HALF_OPEN = "half_open"  # проверка восстановления


class CircuitBreakerOpenError(Exception):
    """Raised when circuit breaker is OPEN and rejects the call."""


class CircuitBreaker:
    """
    Три состояния:
      CLOSED   → считает ошибки; при достижении порога → OPEN
      OPEN     → сразу reject; после recovery_timeout → HALF_OPEN
      HALF_OPEN → пропускает один вызов; успех → CLOSED, ошибка → OPEN
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 1,
        name: str = "default",
    ) -> None:
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._half_open_max_calls = half_open_max_calls
        self._name = name

        self._state = CircuitBreakerState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._half_open_calls = 0
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CircuitBreakerState:
        return self._state

    @property
    def failure_count(self) -> int:
        return self._failure_count

    async def call(self, func: Callable[[], Awaitable[T]]) -> T:
        async with self._lock:
            if self._state == CircuitBreakerState.OPEN:
                elapsed = time.monotonic() - self._last_failure_time
                if elapsed >= self._recovery_timeout:
                    self._state = CircuitBreakerState.HALF_OPEN
                    self._half_open_calls = 0
                    logger.info("CircuitBreaker[%s] OPEN → HALF_OPEN", self._name)
                else:
                    raise CircuitBreakerOpenError(
                        f"Circuit breaker [{self._name}] is OPEN, retry in "
                        f"{self._recovery_timeout - elapsed:.0f}s"
                    )

            if self._state == CircuitBreakerState.HALF_OPEN:
                if self._half_open_calls >= self._half_open_max_calls:
                    raise CircuitBreakerOpenError(
                        f"Circuit breaker [{self._name}] is HALF_OPEN, waiting for probe result"
                    )
                self._half_open_calls += 1

        try:
            result = await func()
        except CircuitBreakerOpenError:
            raise
        except Exception:
            await self._on_failure()
            raise
        else:
            await self._on_success()
            return result

    async def _on_success(self) -> None:
        async with self._lock:
            if self._state == CircuitBreakerState.HALF_OPEN:
                logger.info("CircuitBreaker[%s] HALF_OPEN → CLOSED", self._name)
            self._failure_count = 0
            self._state = CircuitBreakerState.CLOSED

    async def _on_failure(self) -> None:
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.monotonic()
            if (
                self._state == CircuitBreakerState.HALF_OPEN
                or self._failure_count >= self._failure_threshold
            ):
                if self._state != CircuitBreakerState.OPEN:
                    logger.warning(
                        "CircuitBreaker[%s] → OPEN (failures=%d)",
                        self._name,
                        self._failure_count,
                    )
                self._state = CircuitBreakerState.OPEN
