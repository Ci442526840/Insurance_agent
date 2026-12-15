from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.modules.policy.repository import PolicyRepository
from app.modules.policy.schemas import PolicyDetailOut, PolicyPageOut, PolicySummaryOut


class PolicyService:
    """保单只读服务。"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = PolicyRepository(session)

    @staticmethod
    def _summary(policy, product_name: str) -> PolicySummaryOut:
        return PolicySummaryOut(
            id=policy.id,
            product_id=policy.product_id,
            product_name=product_name,
            policy_number=policy.policy_number,
            status=policy.status,
            effective_at=policy.effective_at,
            expires_at=policy.expires_at,
        )

    @staticmethod
    def _detail(policy, product_name: str) -> PolicyDetailOut:
        return PolicyDetailOut(
            id=policy.id,
            product_id=policy.product_id,
            product_name=product_name,
            policy_number=policy.policy_number,
            status=policy.status,
            effective_at=policy.effective_at,
            expires_at=policy.expires_at,
            application_no=policy.application_no,
            holder_name=policy.holder_name,
            insured_name=policy.insured_name,
            insured_id_no_masked=policy.insured_id_no_masked,
            insured_phone=policy.insured_phone,
            coverage_amount=policy.coverage_amount,
            premium_amount=policy.premium_amount,
            payment_frequency=policy.payment_frequency,
            beneficiary=policy.beneficiary,
            policy_snapshot=policy.policy_snapshot,
            coverage_snapshot=policy.coverage_snapshot,
            paid_at=policy.paid_at,
            issued_at=policy.issued_at,
        )

    async def list_by_user(
        self, user_id: int, *, page: int = 1, page_size: int = 20
    ) -> PolicyPageOut:
        offset = (page - 1) * page_size
        rows = await self.repository.list_with_product(
            user_id, offset=offset, limit=page_size
        )
        total = await self.repository.count_by_user(user_id)
        return PolicyPageOut(
            items=[self._summary(policy, name) for policy, name in rows],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def get_owned(self, policy_id: UUID, user_id: int) -> PolicyDetailOut:
        row = await self.repository.find_owned_with_product(policy_id, user_id)
        if row is None:
            raise NotFoundError("保单不存在")
        return self._detail(row[0], row[1])

    async def get_owned_by_number(self, policy_number: str, user_id: int) -> PolicyDetailOut:
        row = await self.repository.find_owned_by_number_with_product(
            policy_number, user_id
        )
        if row is None:
            raise NotFoundError("保单不存在")
        return self._detail(row[0], row[1])
