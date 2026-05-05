from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.user import UserRepository
from app.repositories.note import NoteRepository
from app.repositories.token import RefreshTokenRepository


class UnitOfWork:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def __aenter__(self) -> "UnitOfWork":
        self._session: AsyncSession = self._session_factory()
        self.users = UserRepository(self._session)
        self.notes = NoteRepository(self._session)
        self.refresh_tokens = RefreshTokenRepository(self._session)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is not None:
            await self.rollback()
        await self._session.close()

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()
