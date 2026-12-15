from langchain.agents.middleware import AgentMiddleware, ModelRequest

from app.agents.context_utils import trim_model_messages


class ContextTrimMiddleware(AgentMiddleware):
    """在模型调用前裁剪消息，但保留 Checkpointer 原始历史。"""

    async def awrap_model_call(self, request: ModelRequest, handler):
        trimmed = trim_model_messages(request.messages)
        return await handler(request.override(messages=trimmed))
