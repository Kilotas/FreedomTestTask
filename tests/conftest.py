from contextlib import asynccontextmanager
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from app.api.deps import get_auth_service, get_current_user, get_note_service
from app.cache.factory import init_cache
from app.schemas.messaging import MessageResponse
from app.schemas.note import NoteResponse
from app.schemas.user import UserResponse


# ──────────────────────────────────────────────
# App с тестовым lifespan (без реальных сервисов)
# ──────────────────────────────────────────────

@asynccontextmanager
async def test_lifespan(app):
    init_cache(use_redis=False)
    app.state.publisher = AsyncMock()
    yield


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def test_app():
    from app.main import app
    app.router.lifespan_context = test_lifespan
    return app


# ──────────────────────────────────────────────
# Общие данные
# ──────────────────────────────────────────────

USER_ID = 1
USER_EMAIL = "test@example.com"
USER_PASSWORD = "password123"

FAKE_ACCESS = "fake.access.token"
FAKE_REFRESH = "fake.refresh.token"

NOTE_ID = 1
NOTE_DATA = {
    "id": NOTE_ID,
    "title": "Test note",
    "content": "Some content",
    "user_id": USER_ID,
    "is_archived": False,
    "tags": ["python"],
    "created_at": datetime.now(timezone.utc).isoformat(),
    "updated_at": datetime.now(timezone.utc).isoformat(),
}


# ──────────────────────────────────────────────
# Fixtures: current user
# ──────────────────────────────────────────────

@pytest.fixture
def fake_user() -> UserResponse:
    return UserResponse(
        id=USER_ID,
        email=USER_EMAIL,
        role="user",
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )


# ──────────────────────────────────────────────
# Fixtures: mock services
# ──────────────────────────────────────────────

@pytest.fixture
def mock_auth_service(fake_user):
    from app.schemas.token import TokenPair, AccessTokenResponse
    svc = AsyncMock()
    svc.register.return_value = TokenPair(access_token=FAKE_ACCESS, refresh_token=FAKE_REFRESH)
    svc.login.return_value = TokenPair(access_token=FAKE_ACCESS, refresh_token=FAKE_REFRESH)
    svc.refresh.return_value = AccessTokenResponse(access_token=FAKE_ACCESS)
    svc.logout.return_value = None
    svc.get_current_user.return_value = fake_user
    return svc


@pytest.fixture
def mock_note_service():
    svc = AsyncMock()
    svc.create.return_value = NoteResponse(**NOTE_DATA)
    svc.get_by_id.return_value = NoteResponse(**NOTE_DATA)
    svc.get_many.return_value = MagicMock(items=[NoteResponse(**NOTE_DATA)], total=1, offset=0, limit=20)
    svc.update.return_value = NoteResponse(**{**NOTE_DATA, "title": "Updated"})
    svc.archive.return_value = NoteResponse(**{**NOTE_DATA, "is_archived": True})
    svc.delete.return_value = None
    return svc


# ──────────────────────────────────────────────
# Fixtures: HTTP clients
# ──────────────────────────────────────────────

@pytest_asyncio.fixture
async def auth_client(test_app, mock_auth_service, fake_user):
    """Клиент с мок auth-сервисом, без авторизации."""
    test_app.dependency_overrides[get_auth_service] = lambda: mock_auth_service
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        yield client
    test_app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def notes_client(test_app, mock_note_service, fake_user):
    """Клиент с мок note-сервисом и авторизованным пользователем."""
    test_app.dependency_overrides[get_note_service] = lambda: mock_note_service
    test_app.dependency_overrides[get_current_user] = lambda: fake_user
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        yield client
    test_app.dependency_overrides.clear()
