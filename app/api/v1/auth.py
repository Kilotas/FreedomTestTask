from fastapi import APIRouter, Request, status

from app.api.deps import AuthServiceDep, CurrentUser
from app.core.limiter import limiter
from app.schemas.token import TokenPair, RefreshRequest, AccessTokenResponse
from app.schemas.user import UserRegister, UserResponse

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def register(request: Request, data: UserRegister, auth_service: AuthServiceDep) -> TokenPair:
    return await auth_service.register(data)


@router.post("/login", response_model=TokenPair)
@limiter.limit("10/minute")
async def login(request: Request, data: UserRegister, auth_service: AuthServiceDep) -> TokenPair:
    return await auth_service.login(data.email, data.password)


@router.post("/refresh", response_model=AccessTokenResponse)
async def refresh(data: RefreshRequest, auth_service: AuthServiceDep) -> AccessTokenResponse:
    return await auth_service.refresh(data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshRequest, auth_service: AuthServiceDep) -> None:
    await auth_service.logout(data.refresh_token)


@router.get("/me", response_model=UserResponse)
async def me(current_user: CurrentUser) -> UserResponse:
    return current_user
