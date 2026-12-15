from app.core.exceptions import ApplicationError


class ChatThreadNotFoundError(ApplicationError):
    """会话不存在或者不属于当前用户"""
    status_code: int = 404
    code: str = "CHAT_THREAD_NOT_FOUND"
    message: str = "会话不存在或者不属于当前用户"
