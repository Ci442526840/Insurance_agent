from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem


class InsurancePlanRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_by_user(self, user_id: int) -> list[InsurancePlan]:
        result = await self.session.execute(
            select(InsurancePlan)
            .where(InsurancePlan.user_id == user_id)
            .order_by(InsurancePlan.created_at.desc())
        )
        return list(result.scalars().all())

    async def find_owned(self, plan_id, user_id: int) -> InsurancePlan | None:
        """同时校验归属，防止越权访问他人方案。"""
        result = await self.session.execute(
            select(InsurancePlan).where(
                InsurancePlan.id == plan_id,
                InsurancePlan.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_items(self, plan_id) -> list[InsurancePlanItem]:
        result = await self.session.execute(
            select(InsurancePlanItem)
            .where(InsurancePlanItem.plan_id == plan_id)
            .order_by(InsurancePlanItem.priority.asc())
        )
        return list(result.scalars().all())

    async def add(self, plan: InsurancePlan, items: list[InsurancePlanItem]) -> InsurancePlan:
        self.session.add(plan)
        await self.session.flush()
        for item in items:
            item.plan_id = plan.id
            self.session.add(item)
        await self.session.flush()
        return plan

    async def delete(self, plan: InsurancePlan) -> None:
        # 方案项由外键 ON DELETE CASCADE 自动清理
        await self.session.delete(plan)
