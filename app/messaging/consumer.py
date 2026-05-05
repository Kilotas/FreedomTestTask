import json
import logging
from typing import Any, Callable

import aio_pika
from aio_pika.abc import AbstractIncomingMessage

from app.schemas.messaging import NoteOperation, MessageResponse
from app.repositories.protocols import NoteFilter
from app.uow.protocols import IUnitOfWork

logger = logging.getLogger(__name__)


class RabbitMQConsumer:
    def __init__(self, url: str, queue_name: str, uow_factory: Callable[[], IUnitOfWork]) -> None:
        self._url = url
        self._queue_name = queue_name
        self._uow_factory = uow_factory

    async def start(self) -> None:
        self._connection = await aio_pika.connect_robust(self._url)
        self._channel = await self._connection.channel()
        await self._channel.set_qos(prefetch_count=10)

        queue = await self._channel.declare_queue(self._queue_name, durable=True)
        await queue.consume(self._handle_message)
        logger.info("RabbitMQ consumer started, queue=%s", self._queue_name)

    async def _handle_message(self, message: AbstractIncomingMessage) -> None:
        async with message.process():
            try:
                body = json.loads(message.body)
                response = await self._dispatch(body["operation"], body["payload"])
            except Exception as e:
                logger.exception("Consumer error: %s", e)
                response = MessageResponse(success=False, error=str(e))

            if message.reply_to:
                await self._channel.default_exchange.publish(
                    aio_pika.Message(
                        body=response.model_dump_json().encode(),
                        correlation_id=message.correlation_id,
                        content_type="application/json",
                    ),
                    routing_key=message.reply_to,
                )

    async def _dispatch(self, operation: str, payload: dict[str, Any]) -> MessageResponse:
        async with self._uow_factory() as uow:
            match operation:
                case NoteOperation.CREATE:
                    note = await uow.notes.create(**payload)
                    await uow.commit()
                    return MessageResponse(success=True, data=_serialize(note))

                case NoteOperation.GET:
                    note = await uow.notes.get_by_id_and_user(
                        id=payload["id"], user_id=payload["user_id"]
                    )
                    if note is None:
                        return MessageResponse(success=False, error="Note not found")
                    return MessageResponse(success=True, data=_serialize(note))

                case NoteOperation.GET_MANY:
                    note_filter = NoteFilter(**payload)
                    notes, total = await uow.notes.get_many(note_filter)
                    return MessageResponse(
                        success=True,
                        data={"items": [_serialize(n) for n in notes], "total": total},
                    )

                case NoteOperation.UPDATE:
                    note = await uow.notes.update(payload["id"], **payload["data"])
                    await uow.commit()
                    if note is None:
                        return MessageResponse(success=False, error="Note not found")
                    return MessageResponse(success=True, data=_serialize(note))

                case NoteOperation.ARCHIVE:
                    note = await uow.notes.archive(payload["id"])
                    await uow.commit()
                    if note is None:
                        return MessageResponse(success=False, error="Note not found")
                    return MessageResponse(success=True, data=_serialize(note))

                case NoteOperation.DELETE:
                    deleted = await uow.notes.delete(payload["id"])
                    await uow.commit()
                    return MessageResponse(success=deleted, error=None if deleted else "Note not found")

                case _:
                    return MessageResponse(success=False, error=f"Unknown operation: {operation}")

    async def close(self) -> None:
        if hasattr(self, "_connection"):
            await self._connection.close()
            logger.info("RabbitMQ consumer disconnected")


def _serialize(note) -> dict:
    return {
        "id": note.id,
        "title": note.title,
        "content": note.content,
        "user_id": note.user_id,
        "is_archived": note.is_archived,
        "tags": note.tags,
        "created_at": note.created_at.isoformat(),
        "updated_at": note.updated_at.isoformat(),
    }
