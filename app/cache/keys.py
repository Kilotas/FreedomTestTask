def note_key(note_id: int) -> str:
    return f"note:{note_id}"


def note_list_key(user_id: int, offset: int, limit: int, search: str | None, is_archived: bool | None, tags: list[str]) -> str:
    tags_part = ",".join(sorted(tags)) if tags else ""
    return f"notes:user:{user_id}:off:{offset}:lim:{limit}:s:{search}:arch:{is_archived}:tags:{tags_part}"


def user_notes_tag(user_id: int) -> str:
    """Тег для всех заметок пользователя — инвалидирует списки при изменении."""
    return f"user:{user_id}:notes"
