from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.infra.database import get_session
from app.modules.auth.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["认证接口"])


def get_service(session: AsyncSession = Depends(get_session)) -> AuthService:
    return AuthService(session)


@router.post("/login", response_model=TokenResponse, summary="登录")
async def login(
    request: LoginRequest,
    service: AuthService = Depends(get_service),
):
    return await service.login(request.username, request.password)


@router.post("/register", response_model=TokenResponse, summary="注册")
async def register(
    request: RegisterRequest,
    service: AuthService = Depends(get_service),
):
    return await service.register(request)


@router.get("/me", response_model=UserResponse, summary="当前用户信息")
async def me(
    user_id: Annotated[int, Depends(get_current_user)],
    service: AuthService = Depends(get_service),
):
    return await service.get_by_id(user_id)
