"""
Entrypoint воркера.
Запуск: python worker.py
"""
import asyncio
import logging
import signal

from app.config import get_settings
from app.core.logging_config import setup_logging
from app.db.base import async_session_factory, dispose_engine
from app.messaging.consumer import RabbitMQConsumer
from app.uow.uow import UnitOfWork

logger = logging.getLogger(__name__)


def uow_factory() -> UnitOfWork:
    return UnitOfWork(async_session_factory)


async def main() -> None:
    setup_logging()
    settings = get_settings()

    consumer = RabbitMQConsumer(
        url=settings.rabbitmq_url,
        queue_name=settings.rabbitmq_notes_queue,
        uow_factory=uow_factory,
    )

    loop = asyncio.get_running_loop()
    stop_event = asyncio.Event()

    def _handle_signal() -> None:
        logger.info("Shutdown signal received")
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _handle_signal)

    await consumer.start()
    logger.info("Worker started. Waiting for messages...")

    await stop_event.wait()

    logger.info("Shutting down worker...")
    await consumer.close()
    await dispose_engine()
    logger.info("Worker stopped")


if __name__ == "__main__":
    asyncio.run(main())



