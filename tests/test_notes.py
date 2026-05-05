import pytest
from httpx import AsyncClient

from tests.conftest import NOTE_ID, NOTE_DATA


@pytest.mark.asyncio
async def test_create_note(notes_client: AsyncClient, mock_note_service):
    response = await notes_client.post(
        "/api/v1/notes",
        json={"title": "Test note", "content": "Some content", "tags": ["python"]},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == NOTE_DATA["title"]
    assert body["is_archived"] is False
    mock_note_service.create.assert_called_once()


@pytest.mark.asyncio
async def test_create_note_empty_title_rejected(notes_client: AsyncClient):
    response = await notes_client.post(
        "/api/v1/notes",
        json={"title": "   ", "content": "content"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_notes(notes_client: AsyncClient, mock_note_service):
    response = await notes_client.get("/api/v1/notes")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    mock_note_service.get_many.assert_called_once()


@pytest.mark.asyncio
async def test_list_notes_with_filters(notes_client: AsyncClient, mock_note_service):
    response = await notes_client.get(
        "/api/v1/notes",
        params={"search": "test", "is_archived": False, "offset": 0, "limit": 10},
    )
    assert response.status_code == 200
    _, kwargs = mock_note_service.get_many.call_args
    assert kwargs["search"] == "test"
    assert kwargs["limit"] == 10


@pytest.mark.asyncio
async def test_get_note_by_id(notes_client: AsyncClient, mock_note_service):
    response = await notes_client.get(f"/api/v1/notes/{NOTE_ID}")
    assert response.status_code == 200
    assert response.json()["id"] == NOTE_ID
    mock_note_service.get_by_id.assert_called_once_with(NOTE_ID, 1)


@pytest.mark.asyncio
async def test_update_note(notes_client: AsyncClient, mock_note_service):
    response = await notes_client.put(
        f"/api/v1/notes/{NOTE_ID}",
        json={"title": "Updated"},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "Updated"
    mock_note_service.update.assert_called_once()


@pytest.mark.asyncio
async def test_archive_note(notes_client: AsyncClient, mock_note_service):
    response = await notes_client.post(f"/api/v1/notes/{NOTE_ID}/archive")
    assert response.status_code == 200
    assert response.json()["is_archived"] is True
    mock_note_service.archive.assert_called_once_with(NOTE_ID, 1)


@pytest.mark.asyncio
async def test_delete_note(notes_client: AsyncClient, mock_note_service):
    response = await notes_client.delete(f"/api/v1/notes/{NOTE_ID}")
    assert response.status_code == 204
    mock_note_service.delete.assert_called_once_with(NOTE_ID, 1)
