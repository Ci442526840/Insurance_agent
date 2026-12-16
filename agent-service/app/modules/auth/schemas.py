from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginRequest(BaseModel):
    """登录请求"""

    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip()


class RegisterRequest(BaseModel):
    """注册请求"""

    username: str = Field(min_length=3, max_length=80)
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=6, max_length=128)
    display_name: str | None = Field(default=None, max_length=100)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.strip()

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, value: str) -> str:
        value = value.strip().lower()
        # 轻量邮箱格式校验，避免引入 email-validator 依赖
        if value.count("@") != 1 or not value.split("@")[0] or "." not in value.split("@")[1]:
            raise ValueError("邮箱格式不正确")
        return value


class UserResponse(BaseModel):
    """用户信息响应（前端会话所需字段）"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    display_name: str | None = None


class TokenResponse(BaseModel):
    """登录/注册成功响应"""

    access_token: str
    token_type: str = "Bearer"
    user: UserResponse
