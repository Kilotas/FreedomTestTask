from sqlalchemy import select, func, or_, and_
from sqlalchemy.dialects.postgresql import array

from app.models.note import Note
from app.repositories.base import SQLAlchemyRepository
from app.repositories.protocols import NoteFilter


class NoteRepository(SQLAlchemyRepository[Note]):
    model = Note

    async def get_by_id_and_user(self, id: int, user_id: int) -> Note | None:
        result = await self.session.execute(
            select(Note).where(Note.id == id, Note.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_many(self, filter: NoteFilter) -> tuple[list[Note], int]:
        where = [Note.user_id == filter.user_id]

        if filter.is_archived is not None:
            where.append(Note.is_archived == filter.is_archived)

        if filter.tags:
            # Заметка должна содержать все переданные теги
            where.append(Note.tags.contains(filter.tags))

        if filter.search:
            term = f"%{filter.search}%"
            where.append(
                or_(Note.title.ilike(term), Note.content.ilike(term))
            )

        base_stmt = select(Note).where(and_(*where))

        total = await self.session.scalar(
            select(func.count()).select_from(base_stmt.subquery())
        )

        result = await self.session.execute(
            base_stmt
            .order_by(Note.created_at.desc())
            .offset(filter.offset)
            .limit(filter.limit)
        )
        return result.scalars().all(), total or 0

    async def archive(self, id: int) -> Note | None:
        return await self.update(id, is_archived=True)

    async def bulk_create(self, notes: list[dict]) -> list[Note]:
        objects = [Note(**data) for data in notes]
        self.session.add_all(objects)
        await self.session.flush()
        for obj in objects:
            await self.session.refresh(obj)
        return objects
