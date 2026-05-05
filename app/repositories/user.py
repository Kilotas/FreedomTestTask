from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.user import User
from app.repositories.base import SQLAlchemyRepository


class UserRepository(SQLAlchemyRepository[User]):
    model = User

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def get_with_notes(self, id: int) -> User | None:
        result = await self.session.execute(
            select(User)
            .where(User.id == id)
            .options(selectinload(User.notes))
        )
        return result.scalar_one_or_none()
