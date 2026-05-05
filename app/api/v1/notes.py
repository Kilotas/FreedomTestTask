from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, NoteServiceDep
from app.schemas.note import NoteCreate, NoteUpdate, NoteResponse, NoteListResponse

router = APIRouter(prefix="/notes", tags=["Notes"])


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
async def create_note(
    data: NoteCreate,
    current_user: CurrentUser,
    note_service: NoteServiceDep,
) -> NoteResponse:
    return await note_service.create(current_user.id, data)


@router.get("", response_model=NoteListResponse)
async def list_notes(
    current_user: CurrentUser,
    note_service: NoteServiceDep,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    is_archived: bool | None = Query(None),
    tags: list[str] = Query(default=[]),
) -> NoteListResponse:
    return await note_service.get_many(
        user_id=current_user.id,
        offset=offset,
        limit=limit,
        search=search,
        is_archived=is_archived,
        tags=tags,
    )


@router.get("/{note_id}", response_model=NoteResponse)
async def get_note(
    note_id: int,
    current_user: CurrentUser,
    note_service: NoteServiceDep,
) -> NoteResponse:
    return await note_service.get_by_id(note_id, current_user.id)


@router.put("/{note_id}", response_model=NoteResponse)
async def update_note(
    note_id: int,
    data: NoteUpdate,
    current_user: CurrentUser,
    note_service: NoteServiceDep,
) -> NoteResponse:
    return await note_service.update(note_id, current_user.id, data)


@router.post("/{note_id}/archive", response_model=NoteResponse)
async def archive_note(
    note_id: int,
    current_user: CurrentUser,
    note_service: NoteServiceDep,
) -> NoteResponse:
    return await note_service.archive(note_id, current_user.id)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: int,
    current_user: CurrentUser,
    note_service: NoteServiceDep,
) -> None:
    await note_service.delete(note_id, current_user.id)
