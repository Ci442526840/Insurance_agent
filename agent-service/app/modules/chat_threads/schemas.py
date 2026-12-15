from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, ConfigDict


class ChatThreadCreate(BaseModel):
    """创建会话请求"""

    title: str = Field(default="新会话", min_length=1, max_length=200)

    @field_validator("title", mode="before")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return value.strip()


class ChatThreadResponse(BaseModel):
    """会话响应"""
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    """历史消息"""
    model_config = ConfigDict(from_attributes=True)
    role: Literal["user", "assistant"]
    content: str
    # 绑定在该轮 AI 回复上的附加信息（对象或数组均可）
    additional_info: Any | None = None


class ChatHistoryResponse(BaseModel):
    """会话历史响应"""
    model_config = ConfigDict(from_attributes=True)
    thread_id: UUID
    messages: list[ChatMessageResponse]
    # 当前未处理的中断确认信息
    interrupt: Any | None = None
