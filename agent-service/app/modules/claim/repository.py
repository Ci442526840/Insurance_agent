from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.claim.models import Claim
from app.modules.policy.models import Policy
from app.modules.product.models import Product


class ClaimRepository:
    """理赔仓储：所有查询必须同时约束 user_id 与资源归属。"""

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _conditions(
        user_id: int,
        policy_id: UUID | None,
        claim_number: str | None,
    ) -> list:
        conditions = [Claim.user_id == user_id]
        if policy_id is not None:
            conditions.append(Claim.policy_id == policy_id)
        if claim_number:
            conditions.append(Claim.claim_number == claim_number)
        return conditions

    async def list_with_relations(
        self,
        user_id: int,
        *,
        policy_id: UUID | None = None,
        claim_number: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> list[tuple[Claim, str | None, str | None]]:
        result = await self.session.execute(
            select(Claim, Policy.policy_number, Product.name)
            .outerjoin(
                Policy,
                (Policy.id == Claim.policy_id) & (Policy.user_id == Claim.user_id),
            )
            .outerjoin(Product, Product.id == Claim.product_id)
            .where(
                *self._conditions(user_id, policy_id, claim_number)
            )
            .order_by(Claim.updated_at.desc(), Claim.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return [(row[0], row[1], row[2]) for row in result.all()]

    async def count_by_user(
        self,
        user_id: int,
        *,
        policy_id: UUID | None = None,
        claim_number: str | None = None,
    ) -> int:
        result = await self.session.scalar(
            select(func.count())
            .select_from(Claim)
            .where(*self._conditions(user_id, policy_id, claim_number))
        )
        return int(result or 0)

    async def find_owned_with_relations(
        self, claim_id: UUID, user_id: int
    ) -> tuple[Claim, str | None, str | None] | None:
        result = await self.session.execute(
            select(Claim, Policy.policy_number, Product.name)
            .outerjoin(
                Policy,
                (Policy.id == Claim.policy_id) & (Policy.user_id == Claim.user_id),
            )
            .outerjoin(Product, Product.id == Claim.product_id)
            .where(Claim.id == claim_id, Claim.user_id == user_id)
        )
        row = result.first()
        return (row[0], row[1], row[2]) if row else None

    async def find_owned_by_number_with_relations(
        self, claim_number: str, user_id: int
    ) -> tuple[Claim, str | None, str | None] | None:
        result = await self.session.execute(
            select(Claim, Policy.policy_number, Product.name)
            .outerjoin(
                Policy,
                (Policy.id == Claim.policy_id) & (Policy.user_id == Claim.user_id),
            )
            .outerjoin(Product, Product.id == Claim.product_id)
            .where(Claim.claim_number == claim_number, Claim.user_id == user_id)
        )
        row = result.first()
        return (row[0], row[1], row[2]) if row else None
