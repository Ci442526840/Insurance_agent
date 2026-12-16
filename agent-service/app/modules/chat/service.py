import asyncio
from typing import Any, AsyncGenerator

from fastapi.sse import ServerSentEvent
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.context import InsuranceAgentContext
from app.agents.extra_info import collect_tool_extras, merge_extras
from app.core.config import settings
from app.core.logging import get_logger
from app.modules.chat.schemas import ChatRequest
from app.modules.chat_threads.repository import ChatThreadRepository
from app.modules.chat_threads.exception import ChatThreadNotFoundError

logger = get_logger(__name__)


def _extract_text(data: Any) -> str:
    """从事件 data 中提取可展示的 AI 文本，兼容完整消息与流式 delta。"""
    # 完整 AIMessage（规则回复 / 非流式节点）
    if isinstance(data, AIMessage):
        return data.text or ""
    # (AIMessage, metadata) 元组
    if isinstance(data, tuple) and data:
        return _extract_text(data[0])
    # 流式增量
    if isinstance(data, dict):
        if isinstance(data.get("delta"), dict):
            delta = data["delta"]
            if delta.get("text"):
                return str(delta["text"])
        chunk = data.get("chunk")
        if chunk is not None:
            text = getattr(chunk, "text", "")
            if text:
                return str(text)
        # LangGraph values 事件里的 messages 列表不在这里输出，避免重复
    return ""


class ChatService:
    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def chat_stream(
            self,
            user_id: int,
            request: ChatRequest
    ) -> AsyncGenerator[ServerSentEvent, Any]:
        # 1.校验会话是否属于当前用户
        thread = await self.repository.find_owned(request.thread_id, user_id)
        if thread is None:
            raise ChatThreadNotFoundError(request.thread_id)

        # 2.构造图输入：普通消息 或 interrupt 决策恢复
        if request.decision:
            graph_input: Any = Command(resume=request.decision)
        else:
            graph_input = {
                "messages": [HumanMessage(content=request.message or "")],
                "route_reason": "",
                "additional_info": [],
            }

        # 3.会话配置：thread_id 用于恢复状态；user_id 走顶层 context，
        #   供 ToolRuntime 注入，不进入 state、不暴露给大模型
        config = {"configurable": {"thread_id": str(request.thread_id)}}
        context = InsuranceAgentContext(user_id=user_id)

        # 4.流式调用：独立等待下一个事件，超时仅发送注释心跳，不取消图执行。
        emitted = 0
        pending_task: asyncio.Task | None = None
        try:
            stream = await self.agent.astream_events(
                graph_input,
                config,
                context=context,
                version="v3",
            )
            iterator = stream.__aiter__()
            pending_task = asyncio.create_task(iterator.__anext__())

            while True:
                done, _ = await asyncio.wait(
                    {pending_task},
                    timeout=settings.agent.sse_heartbeat_seconds,
                )
                if not done:
                    yield ServerSentEvent(comment="heartbeat")
                    continue

                try:
                    event = pending_task.result()
                except StopAsyncIteration:
                    break

                # LangGraph v3：type/method/params
                if event.get("type") == "event":
                    method = event.get("method")
                    if method == "messages":
                        data = event.get("params", {}).get("data")
                        # 已输出流式增量时跳过 v3 的完整 AIMessage，避免重复。
                        if (
                            emitted > 0
                            and isinstance(data, tuple)
                            and isinstance(data[0], AIMessage)
                            and data[0].text
                        ):
                            pass
                        else:
                            text = _extract_text(data)
                            if text:
                                yield ServerSentEvent(data=text, event="message")
                                emitted += 1

                # 兼容标准 astream_events v2 结构
                kind = event.get("event", "")
                if kind == "on_chat_model_stream":
                    text = _extract_text(event.get("data", {}))
                    if text:
                        yield ServerSentEvent(data=text, event="message")
                        emitted += 1

                if kind == "on_chain_stream":
                    chunk = event.get("data", {}).get("chunk")
                    if isinstance(chunk, dict) and chunk.get("__interrupt__"):
                        yield ServerSentEvent(data=chunk["__interrupt__"], event="interrupt")

                pending_task = asyncio.create_task(iterator.__anext__())

        except Exception:
            logger.exception("SSE 图执行失败", thread_id=str(request.thread_id))
            yield ServerSentEvent(
                data={"message": "服务处理失败，请稍后重试"},
                event="error",
            )
            yield ServerSentEvent(
                data={"thread_id": str(request.thread_id), "finish_reason": "error"},
                event="done",
            )
            return
        finally:
            if pending_task is not None and not pending_task.done():
                pending_task.cancel()

        # 5.从最终状态补充附加信息与中断；失败时同样返回 error 事件。
        try:
            snapshot = await self.agent.aget_state(config)
            values = snapshot.values or {}
            if emitted == 0:
                for message in reversed(values.get("messages", [])):
                    if isinstance(message, AIMessage) and message.text:
                        yield ServerSentEvent(data=message.text, event="message")
                        emitted += 1
                        break
            # 子图写入的附加信息（保单/转人工等）优先，顾问工具的条款引用/产品
            # 卡片从本轮 ToolMessage 还原，二者合并后统一下发。
            extra = merge_extras(
                values.get("additional_info"),
                collect_tool_extras(values.get("messages")),
            )
            if extra:
                yield ServerSentEvent(data=extra, event="additional_info")
            pending = self._get_interrupt(snapshot)
            if pending:
                yield ServerSentEvent(data=pending, event="interrupt")
        except Exception:
            logger.exception("SSE 最终状态读取失败", thread_id=str(request.thread_id))
            yield ServerSentEvent(
                data={"message": "服务状态读取失败，请稍后重试"},
                event="error",
            )
            yield ServerSentEvent(
                data={"thread_id": str(request.thread_id), "finish_reason": "error"},
                event="done",
            )
            return

        # 6.结束标识
        yield ServerSentEvent(
            data={"thread_id": str(request.thread_id), "finish_reason": "stop"},
            event="done",
        )

    @staticmethod
    def _merge_extra(extra: Any) -> dict[str, Any] | None:
        """统一 list[dict] 与 dict 两种写法为一个对象。"""
        if isinstance(extra, list):
            merged: dict[str, Any] = {}
            for item in extra:
                if isinstance(item, dict):
                    merged.update(item)
            extra = merged
        return extra if isinstance(extra, dict) and extra else None

    @staticmethod
    def _get_interrupt(snapshot: Any) -> Any:
        """从 snapshot 取未处理的 interrupt，并规范化为前端契约：
        [{plan, confirm_info, action}]。LangGraph 原始结构是
        [{value: {...}, id, response_schema}]，需剥掉 value 层。
        """
        pending = getattr(snapshot, "interrupts", None)
        if not pending:
            for task in getattr(snapshot, "tasks", None) or []:
                task_interrupts = getattr(task, "interrupts", None)
                if task_interrupts:
                    pending = task_interrupts
                    break
        if not pending:
            return None

        normalized = []
        for item in pending:
            # 兼容 Interrupt 对象（.value）与 dict
            payload = getattr(item, "value", None)
            if payload is None and isinstance(item, dict):
                payload = item.get("value", item)
            if not isinstance(payload, dict):
                continue
            # 只保留前端需要的字段
            clean = {
                k: payload[k]
                for k in ("plan", "confirm_info", "action")
                if k in payload
            }
            if clean:
                normalized.append(clean)
        return normalized or None
