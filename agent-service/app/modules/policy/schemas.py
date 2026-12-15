from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PolicySummaryOut(BaseModel):
    """保单列表项；列表不返回手机号等敏感字段。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: int
    policy_number: str
    status: str
    effective_at: datetime
    expires_at: datetime | None
    product_name: str | None = None


class PolicyDetailOut(PolicySummaryOut):
    """保单详情。user_id 不进入对外响应。"""

    application_no: str | None
    holder_name: str | None
    insured_name: str | None
    insured_id_no_masked: str | None
    insured_phone: str | None
    coverage_amount: Decimal | None
    premium_amount: Decimal | None
    payment_frequency: str | None
    beneficiary: dict | None
    policy_snapshot: dict | None
    coverage_snapshot: dict | None
    paid_at: datetime | None
    issued_at: datetime | None


class PolicyPageOut(BaseModel):
    items: list[PolicySummaryOut] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20
