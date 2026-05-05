import logging

from app.cache.factory import get_cache_service
from app.cache import keys
from app.core.exceptions import NoteNotFoundError, NoteAccessDeniedError, ServiceUnavailableError
from app.messaging.publisher import RabbitMQPublisher
from app.schemas.messaging import NoteOperation
from app.schemas.note import NoteCreate, NoteUpdate, NoteResponse, NoteListResponse

logger = logging.getLogger(__name__)


_UNAVAILABLE = "Service temporarily unavailable"


class NoteService:
    def __init__(self, publisher: RabbitMQPublisher) -> None:
        self._publisher = publisher

    def _unwrap(self, response) -> None:
        """Raise appropriate exception based on response."""
        if not response.success:
            if response.error == _UNAVAILABLE:
                raise ServiceUnavailableError()
            raise NoteNotFoundError(response.error)

    async def create(self, user_id: int, data: NoteCreate) -> NoteResponse:
        response = await self._publisher.call(
            NoteOperation.CREATE,
            {"user_id": user_id, **data.model_dump()},
        )
        self._unwrap(response)

        note = NoteResponse(**response.data)
        cache = get_cache_service()
        await cache.set(
            keys.note_key(note.id),
            response.data,
            tags=[keys.user_notes_tag(user_id)],
        )
        await cache.delete_by_tag(keys.user_notes_tag(user_id))
        return note

    async def get_by_id(self, note_id: int, user_id: int) -> NoteResponse:
        cache = get_cache_service()
        cached = await cache.get(keys.note_key(note_id))
        if cached:
            note = NoteResponse(**cached)
            if note.user_id != user_id:
                raise NoteAccessDeniedError()
            return note

        response = await self._publisher.call(
            NoteOperation.GET,
            {"id": note_id, "user_id": user_id},
        )
        self._unwrap(response)

        await cache.set(
            keys.note_key(note_id),
            response.data,
            tags=[keys.user_notes_tag(user_id)],
        )
        return NoteResponse(**response.data)

    async def get_many(
        self,
        user_id: int,
        offset: int = 0,
        limit: int = 20,
        search: str | None = None,
        is_archived: bool | None = None,
        tags: list[str] | None = None,
    ) -> NoteListResponse:
        cache = get_cache_service()
        cache_key = keys.note_list_key(user_id, offset, limit, search, is_archived, tags or [])
        cached = await cache.get(cache_key)
        if cached:
            return NoteListResponse(**cached)

        response = await self._publisher.call(
            NoteOperation.GET_MANY,
            {
                "user_id": user_id,
                "offset": offset,
                "limit": limit,
                "search": search,
                "is_archived": is_archived,
                "tags": tags or [],
            },
        )
        self._unwrap(response)

        result = NoteListResponse(
            items=response.data["items"],
            total=response.data["total"],
            offset=offset,
            limit=limit,
        )
        await cache.set(
            cache_key,
            result.model_dump(mode="json"),
            tags=[keys.user_notes_tag(user_id)],
        )
        return result

    async def update(self, note_id: int, user_id: int, data: NoteUpdate) -> NoteResponse:
        response = await self._publisher.call(
            NoteOperation.UPDATE,
            {"id": note_id, "data": data.model_dump(exclude_none=True)},
        )
        self._unwrap(response)

        note = NoteResponse(**response.data)
        cache = get_cache_service()
        await cache.set(keys.note_key(note_id), response.data, tags=[keys.user_notes_tag(user_id)])
        await cache.delete_by_tag(keys.user_notes_tag(user_id))
        return note

    async def archive(self, note_id: int, user_id: int) -> NoteResponse:
        response = await self._publisher.call(
            NoteOperation.ARCHIVE,
            {"id": note_id},
        )
        self._unwrap(response)

        cache = get_cache_service()
        await cache.delete(keys.note_key(note_id))
        await cache.delete_by_tag(keys.user_notes_tag(user_id))
        return NoteResponse(**response.data)

    async def delete(self, note_id: int, user_id: int) -> None:
        response = await self._publisher.call(
            NoteOperation.DELETE,
            {"id": note_id},
        )
        self._unwrap(response)

        cache = get_cache_service()
        await cache.delete(keys.note_key(note_id))
        await cache.delete_by_tag(keys.user_notes_tag(user_id))
