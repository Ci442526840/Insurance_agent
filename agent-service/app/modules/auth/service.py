from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError

from app.core.security import create_access_token
from app.modules.auth.exception import (
    InvalidCredentialsError,
    UserAlreadyExistsError,
    UserDisabledError,
)
from app.modules.auth.models import User
from app.modules.auth.repository import UserRepository
from app.modules.auth.schemas import RegisterRequest, TokenResponse, UserResponse

# argon2id，pwdlib 推荐算法；与 pwdlib 生成的 hash 格式一致
password_hash = PasswordHash.recommended()


class AuthService:
    def __init__(self, session):
        self.session = session
        self.repository = UserRepository(session)

    @staticmethod
    def _to_response(user: User) -> UserResponse:
        return UserResponse.model_validate(user)

    def _issue_token(self, user: User) -> TokenResponse:
        return TokenResponse(
            access_token=create_access_token(user.id, user.username),
            token_type="Bearer",
            user=self._to_response(user),
        )

    async def register(self, request: RegisterRequest) -> TokenResponse:
        """注册新用户，成功即签发 token（免二次登录）。"""
        if await self.repository.find_by_username(request.username):
            raise UserAlreadyExistsError("用户名已被注册")
        if await self.repository.find_by_email(request.email):
            raise UserAlreadyExistsError("邮箱已被注册")

        # get_session 使用 autobegin：上面的查询已隐式开启事务，
        # 不能再调用 session.begin()，否则抛 "A transaction is already begun" 导致 500。
        user = User(
            username=request.username,
            email=request.email,
            password_hash=password_hash.hash(request.password),
            display_name=request.display_name or request.username,
            status="active",
        )
        self.session.add(user)
        try:
            await self.session.flush()  # 触发唯一约束校验并拿到自增 id
            await self.session.commit()
        except IntegrityError:
            # 并发注册撞唯一索引时转成业务异常，避免 500
            await self.session.rollback()
            raise UserAlreadyExistsError("用户名或邮箱已被注册") from None

        return self._issue_token(user)

    async def login(self, username: str, password: str) -> TokenResponse:
        """校验密码并签发 token。"""
        user = await self.repository.find_by_username(username)
        if user is None or not password_hash.verify(password, user.password_hash):
            raise InvalidCredentialsError()
        if user.status != "active":
            raise UserDisabledError()
        return self._issue_token(user)

    async def get_by_id(self, user_id: int) -> UserResponse:
        """按 id 查询用户信息，供 /auth/me 使用。"""
        user = await self.repository.find_by_id(user_id)
        if user is None:
            raise InvalidCredentialsError()
        return self._to_response(user)
