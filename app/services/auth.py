from app.core import security
from app.core.exceptions import (
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    TokenInvalidError,
    UserInactiveError,
)
from app.schemas.token import TokenPair, AccessTokenResponse
from app.schemas.user import UserRegister, UserResponse
from app.uow.protocols import IUnitOfWork


class AuthService:
    def __init__(self, uow: IUnitOfWork) -> None:
        self._uow = uow

    async def register(self, data: UserRegister) -> TokenPair:
        async with self._uow as uow:
            if await uow.users.get_by_email(data.email):
                raise EmailAlreadyExistsError()

            user = await uow.users.create(
                email=data.email,
                hashed_password=security.get_password_hash(data.password),
            )

            access_token = security.create_access_token(user.id)
            refresh_token, expires_at = security.create_refresh_token(user.id)

            await uow.refresh_tokens.create(
                token=refresh_token,
                user_id=user.id,
                expires_at=expires_at,
            )
            await uow.commit()

        return TokenPair(access_token=access_token, refresh_token=refresh_token)

    async def login(self, email: str, password: str) -> TokenPair:
        async with self._uow as uow:
            user = await uow.users.get_by_email(email)
            if not user or not security.verify_password(password, user.hashed_password):
                raise InvalidCredentialsError()

            if not user.is_active:
                raise UserInactiveError()

            access_token = security.create_access_token(user.id)
            refresh_token, expires_at = security.create_refresh_token(user.id)

            await uow.refresh_tokens.create(
                token=refresh_token,
                user_id=user.id,
                expires_at=expires_at,
            )
            await uow.commit()

        return TokenPair(access_token=access_token, refresh_token=refresh_token)

    async def refresh(self, refresh_token: str) -> AccessTokenResponse:
        user_id = security.decode_token(refresh_token, expected_type="refresh")

        async with self._uow as uow:
            token_record = await uow.refresh_tokens.get_by_token(refresh_token)

            if not token_record or token_record.is_revoked:
                raise TokenInvalidError()

            user = await uow.users.get_by_id(user_id)
            if not user or not user.is_active:
                raise TokenInvalidError()

            access_token = security.create_access_token(user.id)

        return AccessTokenResponse(access_token=access_token)

    async def logout(self, refresh_token: str) -> None:
        async with self._uow as uow:
            await uow.refresh_tokens.revoke(refresh_token)
            await uow.commit()

    async def get_current_user(self, user_id: int) -> UserResponse:
        async with self._uow as uow:
            user = await uow.users.get_by_id(user_id)
            if not user:
                raise TokenInvalidError()
            return UserResponse.model_validate(user)
