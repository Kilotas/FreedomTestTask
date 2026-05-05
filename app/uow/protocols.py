from typing import Protocol, runtime_checkable

from app.repositories.protocols import (
    IUserRepository,
    INoteRepository,
    IRefreshTokenRepository,
)


@runtime_checkable
class IUnitOfWork(Protocol):
    users: IUserRepository
    notes: INoteRepository
    refresh_tokens: IRefreshTokenRepository

    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...
    async def __aenter__(self) -> "IUnitOfWork": ...
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None: ...
