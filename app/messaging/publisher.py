import asyncio
import json
import logging
from typing import Any
from uuid import uuid4

import aio_pika
from aio_pika import Message
from aio_pika.abc import AbstractIncomingMessage

from app.core.circuit_breaker import CircuitBreaker, CircuitBreakerOpenError, CircuitBreakerState
from app.core.retry import retry_with_backoff
from app.schemas.messaging import MessageRequest, MessageResponse, NoteOperation

logger = logging.getLogger(__name__)


class RabbitMQPublisher:
    def __init__(
        self,
        url: str,
        queue_name: str,
        timeout: int = 10,
        cb_failure_threshold: int = 5,
        cb_recovery_timeout: float = 30.0,
    ) -> None:
        self._url = url
        self._queue_name = queue_name
        self._timeout = timeout
        self._futures: dict[str, asyncio.Future] = {}
        self._circuit_breaker = CircuitBreaker(
            failure_threshold=cb_failure_threshold,
            recovery_timeout=cb_recovery_timeout,
            name="rabbitmq",
        )

    @property
    def circuit_breaker_state(self) -> CircuitBreakerState:
        return self._circuit_breaker.state

    async def connect(self) -> None:
        await retry_with_backoff(
            self._do_connect,
            max_retries=5,
            base_delay=2.0,
            max_delay=30.0,
            exceptions=(Exception,),
        )

    async def _do_connect(self) -> None:
        self._connection = await aio_pika.connect_robust(self._url)
        self._channel = await self._connection.channel()
        self._exchange = self._channel.default_exchange
        self._reply_queue = await self._channel.declare_queue(exclusive=True, auto_delete=True)
        await self._reply_queue.consume(self._on_response)
        logger.info("RabbitMQ publisher connected, reply_queue=%s", self._reply_queue.name)

    async def _on_response(self, message: AbstractIncomingMessage) -> None:
        async with message.process():
            future = self._futures.pop(message.correlation_id, None)
            if future and not future.done():
                future.set_result(json.loads(message.body))

    async def call(self, operation: NoteOperation, payload: dict[str, Any]) -> MessageResponse:
        try:
            return await self._circuit_breaker.call(
                lambda: self._rpc_call(operation, payload)
            )
        except CircuitBreakerOpenError as e:
            logger.warning("CircuitBreaker rejected call: %s", e)
            return MessageResponse(success=False, error="Service temporarily unavailable")
        except Exception as e:
            logger.error("RabbitMQ call failed: %s", e)
            return MessageResponse(success=False, error="Service temporarily unavailable")

    async def _rpc_call(self, operation: NoteOperation, payload: dict[str, Any]) -> MessageResponse:
        correlation_id = str(uuid4())
        loop = asyncio.get_event_loop()
        future: asyncio.Future = loop.create_future()
        self._futures[correlation_id] = future

        body = MessageRequest(operation=operation, payload=payload).model_dump_json().encode()

        await self._exchange.publish(
            Message(
                body=body,
                correlation_id=correlation_id,
                reply_to=self._reply_queue.name,
                content_type="application/json",
            ),
            routing_key=self._queue_name,
        )

        try:
            raw = await asyncio.wait_for(future, timeout=self._timeout)
            return MessageResponse(**raw)
        except asyncio.TimeoutError:
            self._futures.pop(correlation_id, None)
            logger.error("RabbitMQ RPC timeout: operation=%s", operation)
            raise TimeoutError(f"RPC timeout for operation={operation}")

    async def close(self) -> None:
        if hasattr(self, "_connection"):
            await self._connection.close()
            logger.info("RabbitMQ publisher disconnected")
