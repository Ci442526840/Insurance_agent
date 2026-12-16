from app.core.exceptions import ApplicationError, UnauthorizedError


class UserAlreadyExistsError(ApplicationError):
    """用户名或邮箱已被注册"""

    status_code: int = 409
    code: str = "USER_ALREADY_EXISTS"
    message: str = "用户名或邮箱已被注册"

    def __init__(self, message: str | None = None) -> None:
        if message:
            self.message = message
        super().__init__(self.message)


class InvalidCredentialsError(UnauthorizedError):
    """用户名或密码错误"""

    code: str = "INVALID_CREDENTIALS"

    def __init__(self) -> None:
        super().__init__("用户名或密码错误")


class UserDisabledError(UnauthorizedError):
    """账户已被禁用"""

    code: str = "USER_DISABLED"

    def __init__(self) -> None:
        super().__init__("账户已被禁用，请联系管理员")
