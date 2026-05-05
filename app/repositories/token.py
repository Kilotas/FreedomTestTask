from sqlalchemy import select, update

from app.models.token import RefreshToken
from app.repositories.base import SQLAlchemyRepository


class RefreshTokenRepository(SQLAlchemyRepository[RefreshToken]):
    model = RefreshToken

    async def get_by_token(self, token: str) -> RefreshToken | None:
        result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.token == token)
        )
        return result.scalar_one_or_none()

    async def revoke(self, token: str) -> bool:
        result = await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.token == token)
            .values(is_revoked=True)
            .returning(RefreshToken.id)
        )
        await self.session.flush()
        return result.scalar_one_or_none() is not None

    async def revoke_all_for_user(self, user_id: int) -> int:
        result = await self.session.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.is_revoked == False)
            .values(is_revoked=True)
            .returning(RefreshToken.id)
        )
        await self.session.flush()
        return len(result.fetchall())
