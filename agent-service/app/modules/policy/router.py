from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.infra.database import get_session
from app.modules.policy.schemas import PolicyDetailOut, PolicyPageOut
from app.modules.policy.service import PolicyService

router = APIRouter(prefix="/api/v1/policies", tags=["保单接口"])


def get_service(session: AsyncSession = Depends(get_session)) -> PolicyService:
    return PolicyService(session)


@router.get("", response_model=PolicyPageOut)
async def list_policies(
    user_id: Annotated[int, Depends(get_current_user)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    service: PolicyService = Depends(get_service),
) -> PolicyPageOut:
    return await service.list_by_user(user_id, page=page, page_size=page_size)


@router.get("/by-number/{policy_number}", response_model=PolicyDetailOut)
async def get_policy_by_number(
    policy_number: str,
    user_id: Annotated[int, Depends(get_current_user)],
    service: PolicyService = Depends(get_service),
) -> PolicyDetailOut:
    return await service.get_owned_by_number(policy_number, user_id)


@router.get("/{policy_id}", response_model=PolicyDetailOut)
async def get_policy(
    policy_id: UUID,
    user_id: Annotated[int, Depends(get_current_user)],
    service: PolicyService = Depends(get_service),
) -> PolicyDetailOut:
    return await service.get_owned(policy_id, user_id)
