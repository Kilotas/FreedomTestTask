import pytest
from httpx import AsyncClient

from tests.conftest import USER_EMAIL, USER_PASSWORD, FAKE_ACCESS, FAKE_REFRESH


@pytest.mark.asyncio
async def test_register_returns_tokens(auth_client: AsyncClient, mock_auth_service):
    response = await auth_client.post(
        "/api/v1/auth/register",
        json={"email": USER_EMAIL, "password": USER_PASSWORD},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["access_token"] == FAKE_ACCESS
    assert body["refresh_token"] == FAKE_REFRESH
    mock_auth_service.register.assert_called_once()


@pytest.mark.asyncio
async def test_login_returns_tokens(auth_client: AsyncClient, mock_auth_service):
    response = await auth_client.post(
        "/api/v1/auth/login",
        json={"email": USER_EMAIL, "password": USER_PASSWORD},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"] == FAKE_ACCESS
    mock_auth_service.login.assert_called_once_with(USER_EMAIL, USER_PASSWORD)


@pytest.mark.asyncio
async def test_register_short_password_rejected(auth_client: AsyncClient):
    response = await auth_client.post(
        "/api/v1/auth/register",
        json={"email": USER_EMAIL, "password": "short"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_refresh_returns_access_token(auth_client: AsyncClient, mock_auth_service):
    response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": FAKE_REFRESH},
    )
    assert response.status_code == 200
    assert response.json()["access_token"] == FAKE_ACCESS
    mock_auth_service.refresh.assert_called_once_with(FAKE_REFRESH)


@pytest.mark.asyncio
async def test_logout_returns_204(auth_client: AsyncClient, mock_auth_service):
    response = await auth_client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": FAKE_REFRESH},
    )
    assert response.status_code == 204
    mock_auth_service.logout.assert_called_once_with(FAKE_REFRESH)


@pytest.mark.asyncio
async def test_me_returns_user(auth_client: AsyncClient, test_app, fake_user, mock_auth_service):
    from app.api.deps import get_current_user
    test_app.dependency_overrides[get_current_user] = lambda: fake_user
    response = await auth_client.get("/api/v1/auth/me")
    assert response.status_code == 200
    assert response.json()["email"] == USER_EMAIL
    test_app.dependency_overrides.pop(get_current_user, None)
