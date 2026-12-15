class ApplicationError(Exception):
    """应用业务异常基类"""

    status_code: int = 500                # 默认状态码
    code: str = "APPLICATION_ERROR"       # 默认异常code
    message: str = "服务器内部错误"        # 默认异常提示


class UnauthorizedError(ApplicationError):
    """未认证或 Token 无效"""

    status_code: int = 401
    code: str = "UNAUTHORIZED"
    message: str = "Not authenticated"

    def __init__(self, message: str | None = None) -> None:
        if message:
            self.message = message
        super().__init__(self.message)


class NotFoundError(ApplicationError):
    """资源不存在或不属于当前用户"""

    status_code: int = 404
    code: str = "NOT_FOUND"
    message: str = "资源不存在"

    def __init__(self, message: str | None = None) -> None:
        if message:
            self.message = message
        super().__init__(self.message)
