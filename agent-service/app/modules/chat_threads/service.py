from uuid import UUID

from langchain_core.messages import HumanMessage, AIMessage
from sqlalchemy.ext.asyncio import AsyncSession
from langgraph.graph.state import CompiledStateGraph
from .repository import ChatThreadRepository
from .models import ChatThread
from .exception import ChatThreadNotFoundError
from .schemas import ChatHistoryResponse, ChatMessageResponse


class ChatThreadService:

    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.session = session
        self.repository = ChatThreadRepository(session)
        self.agent = agent

    async def add(self, user_id: int, title: str):
        # 用上下文管理，开启事务，运行完成，自动commit，出现异常，自动rollback
        async with self.session.begin():
            # 创建对象，对象 映射 到数据库 一条数据
            chat_thread = ChatThread(user_id=user_id, title=title)
            # 新增对象，就是插入一条数据
            await self.repository.add(chat_thread)

            return chat_thread

    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        return await self.repository.list_by_user(user_id)

    async def rename(
            self,
            thread_id: UUID,
            user_id: int,
            title: str
    ) -> ChatThread:
        # 用上下文管理，开启事务，运行完成，自动commit，出现异常，自动rollback
        async with self.session.begin():
            # 1.根据thread_id和user_id查询，判断是否匹配
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                # 为None，说明不存在，或者不属于当前用户，抛出异常
                # raise: 就是指扔出去一个异常，代码会立刻终止，结束运行，把异常扔给调用者
                raise ChatThreadNotFoundError

            # 2.查询后直接修改字段，触发数据库更新
            thread.title = title

            # 3.刷新数据，重新从数据库中查出最新值
            await self.session.flush()
            await self.session.refresh(thread)

        return thread

    async def delete(self, thread_id: UUID, user_id: int):
        # 用上下文管理，开启事务，运行完成，自动commit，出现异常，自动rollback
        async with self.session.begin():
            # 1.根据thread_id和user_id查询，判断是否匹配
            thread = await self.repository.find_owned(thread_id, user_id)
            if thread is None:
                # 为None，说明不存在，或者不属于当前用户，抛出异常
                # raise: 就是指扔出去一个异常，代码会立刻终止，结束运行，把异常扔给调用者
                raise ChatThreadNotFoundError
            # 2.删除state中的会话快照
            await self.agent.checkpointer.adelete_thread(thread_id)
            # 3.删除数据库中会话表中的数据
            await self.repository.delete(thread)

    async def get_history(self, thread_id: UUID, user_id: int) -> ChatHistoryResponse:
        # 1.根据thread_id和user_id查询，判断是否匹配
        thread = await self.repository.find_owned(thread_id, user_id)
        if thread is None:
            # 为None，说明不存在，或者不属于当前用户，抛出异常
            # raise: 就是指扔出去一个异常，代码会立刻终止，结束运行，把异常扔给调用者
            raise ChatThreadNotFoundError
        config = {"configurable": {"thread_id": thread_id}}
        snapshot = await self.agent.aget_state(config)
        values = snapshot.values or {}

        # 附加信息按接口文档对象形态返回；兼容子图写入的 list[dict]
        extra = values.get("additional_info")
        if isinstance(extra, list):
            merged = {}
            for item in extra:
                if isinstance(item, dict):
                    merged.update(item)
            extra = merged or None

        messages = []
        for message in values.get("messages", []):
            if isinstance(message, HumanMessage):
                role = "user"
            elif isinstance(message, AIMessage):
                role = "assistant"
            else:
                continue

            if message.content:
                messages.append(ChatMessageResponse(
                    role=role,
                    content=message.text,
                    # 附加信息绑定到最后一条 AI 回复上
                    additional_info=extra if (role == "assistant" and message is values["messages"][-1]) else None
                ))

        # 未处理的 interrupt（方案确认等）
        pending = getattr(snapshot, "interrupts", None)
        if not pending:
            # 部分 LangGraph 版本把中断放在 tasks 中
            tasks = getattr(snapshot, "tasks", None) or []
            for task in tasks:
                task_interrupts = getattr(task, "interrupts", None)
                if task_interrupts:
                    pending = task_interrupts
                    break

        return ChatHistoryResponse(
            thread_id=thread_id,
            messages=messages,
            interrupt=pending or None
        )
