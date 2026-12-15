from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.infra.database import get_session
from app.modules.insurance_plan.schemas import PlanOut
from app.modules.insurance_plan.service import InsurancePlanService

router = APIRouter(prefix="/api/v1/insurance-plans", tags=["保险方案接口"])


def get_service(session: AsyncSession = Depends(get_session)) -> InsurancePlanService:
    return InsurancePlanService(session)


@router.get("", response_model=list[PlanOut])
async def list_plans(
    user_id: int = Depends(get_current_user),
    service: InsurancePlanService = Depends(get_service),
):
    return await service.list_by_user(user_id)


@router.get("/{plan_id}", response_model=PlanOut)
async def get_plan(
    plan_id: UUID,
    user_id: int = Depends(get_current_user),
    service: InsurancePlanService = Depends(get_service),
):
    from fastapi import HTTPException, status

    plan = await service.get_detail(plan_id, user_id)
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="insurance plan not found")
    return plan
