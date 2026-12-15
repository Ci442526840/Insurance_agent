from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.policy.models import Policy
from app.modules.product.models import Product


class PolicyRepository:
    """保单仓储：所有用户数据查询都把 user_id 下推到 SQL。"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_with_product(
        self, user_id: int, *, offset: int = 0, limit: int = 20
    ) -> list[tuple[Policy, str]]:
        result = await self.session.execute(
            select(Policy, Product.name)
            .join(Product, Product.id == Policy.product_id)
            .where(Policy.user_id == user_id)
            .order_by(Policy.effective_at.desc(), Policy.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return [(row[0], row[1]) for row in result.all()]

    async def count_by_user(self, user_id: int) -> int:
        result = await self.session.scalar(
            select(func.count()).select_from(Policy).where(Policy.user_id == user_id)
        )
        return int(result or 0)

    async def find_owned_with_product(
        self, policy_id: UUID, user_id: int
    ) -> tuple[Policy, str] | None:
        result = await self.session.execute(
            select(Policy, Product.name)
            .join(Product, Product.id == Policy.product_id)
            .where(Policy.id == policy_id, Policy.user_id == user_id)
        )
        row = result.first()
        return (row[0], row[1]) if row else None

    async def find_owned_by_number_with_product(
        self, policy_number: str, user_id: int
    ) -> tuple[Policy, str] | None:
        result = await self.session.execute(
            select(Policy, Product.name)
            .join(Product, Product.id == Policy.product_id)
            .where(Policy.policy_number == policy_number, Policy.user_id == user_id)
        )
        row = result.first()
        return (row[0], row[1]) if row else None
