from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core import security
from app.db.base import async_session_factory
from app.messaging.publisher import RabbitMQPublisher
from app.schemas.user import UserResponse
from app.services.auth import AuthService
from app.services.note import NoteService
from app.uow.uow import UnitOfWork

http_bearer = HTTPBearer()


def get_uow() -> UnitOfWork:
    return UnitOfWork(async_session_factory)


def get_auth_service(uow: Annotated[UnitOfWork, Depends(get_uow)]) -> AuthService:
    return AuthService(uow)


def get_publisher(request: Request) -> RabbitMQPublisher:
    return request.app.state.publisher


def get_note_service(publisher: Annotated[RabbitMQPublisher, Depends(get_publisher)]) -> NoteService:
    return NoteService(publisher)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(http_bearer)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> UserResponse:
    user_id = security.decode_token(credentials.credentials, expected_type="access")
    return await auth_service.get_current_user(user_id)


# ── Annotated-алиасы для роутеров ──────────────────────────────────────────

UoWDep = Annotated[UnitOfWork, Depends(get_uow)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
NoteServiceDep = Annotated[NoteService, Depends(get_note_service)]
CurrentUser = Annotated[UserResponse, Depends(get_current_user)]
