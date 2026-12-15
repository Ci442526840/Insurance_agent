from langchain_core.messages import BaseMessage, HumanMessage
from langchain_core.messages.utils import trim_messages

from app.core.config import settings


def trim_model_messages(messages: list[BaseMessage]) -> list[BaseMessage]:
    """仅裁剪模型输入，不修改 Checkpointer 中的完整会话历史。"""
    if not messages:
        return []
    return trim_messages(
        messages,
        max_tokens=settings.agent.context_max_tokens,
        token_counter="approximate",
        strategy="last",
        allow_partial=False,
        include_system=False,
    )


def messages_to_context(messages: list[BaseMessage]) -> list[dict[str, str]]:
    """把裁剪后的消息转成轻量文本上下文。"""
    result: list[dict[str, str]] = []
    for message in trim_model_messages(messages):
        if isinstance(message, HumanMessage):
            role = "user"
        else:
            role = "assistant"
        text = message.text.strip()
        if text:
            result.append({"role": role, "content": text[:2000]})
    return result
