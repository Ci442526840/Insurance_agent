"""认证依赖：从 JWT 或（过渡期）x-user-id 请求头解析当前用户 ID。"""

from typing import Annotated

import jwt
from fastapi import Header, Request

from app.core.config import settings
from app.core.exceptions import UnauthorizedError

BEARER_PREFIX = "Bearer "


def decode_access_token(token: str) -> int:
    """校验 JWT 并返回 user_id，失败时抛出 UnauthorizedError。"""
    try:
        payload = jwt.decode(
            token,
            settings.security.jwt_secret,
            algorithms=[settings.security.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Token 已过期，请重新登录") from None
    except jwt.InvalidTokenError:
        raise UnauthorizedError("无效的 Token") from None

    user_id = payload.get("user_id")
    if user_id is None:
        raise UnauthorizedError("无效的认证凭据")
    try:
        return int(user_id)
    except (TypeError, ValueError):
        raise UnauthorizedError("无效的认证凭据") from None


def create_access_token(user_id: int, username: str | None = None) -> str:
    """签发 access token，供后续 /auth/login 等接口使用。"""
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "exp": now + timedelta(minutes=settings.security.jwt_expire_minutes),
        "iat": now,
    }
    if username:
        payload["username"] = username
    return jwt.encode(payload, settings.security.jwt_secret, algorithm=settings.security.jwt_algorithm)


async def get_current_user(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
    x_user_id: Annotated[int | None, Header(alias="x-user-id")] = None,
) -> int:
    """优先解析 Authorization: Bearer <token>；未携带时按配置回退到 x-user-id。"""
    if authorization:
        if not authorization.startswith(BEARER_PREFIX):
            raise UnauthorizedError("无效的认证凭据")
        token = authorization[len(BEARER_PREFIX):].strip()
        if not token:
            raise UnauthorizedError("无效的认证凭据")
        return decode_access_token(token)

    if settings.security.allow_header_fallback and x_user_id is not None:
        return x_user_id

    raise UnauthorizedError("Not authenticated")
