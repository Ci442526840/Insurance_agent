from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status, Request
from app.core.security import get_current_user
from sqlalchemy.ext.asyncio import AsyncSession
from app.infra.database import get_session
from app.modules.chat_threads.schemas import *
from app.modules.chat_threads.service import ChatThreadService

router = APIRouter(prefix="/api/v1/chat-threads", tags=["会话管理的接口"])


def get_service(request: Request, session: AsyncSession = Depends(get_session)):
    return ChatThreadService(session=session, agent=request.app.state.agent)


@router.post("", response_model=ChatThreadResponse)
async def create_chat_thread(
        request: ChatThreadCreate,
        user_id: Annotated[int, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_service),
):
    """创建会话"""

    return await service.add(user_id, request.title)


@router.get("", response_model=list[ChatThreadResponse])
async def list_chat_threads(
        user_id: Annotated[int, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_service),
):
    """查询当前用户的会话列表"""

    return await service.list_by_user(user_id)


@router.get("/{thread_id}/messages")
async def get_chat_messages(
        thread_id: UUID,
        user_id: Annotated[int, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_service),
):
    """查询会话消息详情"""
    return await service.get_history(thread_id, user_id)


@router.patch("/{thread_id}", response_model=ChatThreadResponse)
async def rename(
        thread_id: UUID,
        request: ChatThreadCreate,
        user_id: Annotated[int, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_service),
):
    """重命名会话"""

    return await service.rename(thread_id, user_id, request.title)


@router.delete("/{thread_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat(
        thread_id: UUID,
        user_id: Annotated[int, Depends(get_current_user)],
        service: ChatThreadService = Depends(get_service),
):
    """删除会话"""

    await service.delete(thread_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
