from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from app.modules.insurance_plan.repository import InsurancePlanRepository
from app.modules.insurance_plan.schemas import PlanCreateIn, PlanItemOut, PlanOut


class InsurancePlanService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = InsurancePlanRepository(session)

    async def list_by_user(self, user_id: int) -> list[PlanOut]:
        plans = await self.repository.list_by_user(user_id)
        result = []
        for plan in plans:
            items = await self.repository.list_items(plan.id)
            out = PlanOut.model_validate(plan)
            out.items = [PlanItemOut.model_validate(i) for i in items]
            result.append(out)
        return result

    async def get_owned(self, plan_id: UUID, user_id: int) -> InsurancePlan | None:
        return await self.repository.find_owned(plan_id, user_id)

    async def get_detail(self, plan_id: UUID, user_id: int) -> PlanOut | None:
        plan = await self.repository.find_owned(plan_id, user_id)
        if plan is None:
            return None
        items = await self.repository.list_items(plan_id)
        out = PlanOut.model_validate(plan)
        out.items = [PlanItemOut.model_validate(i) for i in items]
        return out

    async def create(self, user_id: int, payload: PlanCreateIn) -> PlanOut:
        """保存方案及方案项；user_id 来自 Context，不由调用方提供。"""
        plan = InsurancePlan(
            id=uuid4(),
            user_id=user_id,
            plan_name=payload.plan_name,
            summary=payload.summary,
            insured_profile=payload.insured_profile,
            annual_premium_budget=payload.annual_premium_budget,
            version=1,
            status="uninsured",
        )
        items = [
            InsurancePlanItem(
                id=uuid4(),
                product_id=item.product_id,
                priority=item.priority,
                recommendation_reason=item.recommendation_reason,
                annual_premium_budget=item.annual_premium_budget,
                status="uninsured",
            )
            for item in payload.items
        ]
        async with self.session.begin():
            saved = await self.repository.add(plan, items)
            saved_items = await self.repository.list_items(saved.id)
        out = PlanOut.model_validate(saved)
        out.items = [PlanItemOut.model_validate(i) for i in saved_items]
        return out
