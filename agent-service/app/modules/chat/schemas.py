from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class ChatRequest(BaseModel):
    """对话请求体"""

    thread_id: UUID
    message: str | None = Field(default=None, max_length=8000)
    # interrupt 恢复时提交的用户决策，必须是 JSON object
    decision: dict[str, Any] | None = None
    # 额外上下文，默认 {}
    payload: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_message_or_decision(self) -> "ChatRequest":
        if not self.message and not self.decision:
            raise ValueError("message 与 decision 至少提供一项")
        return self
