from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ClaimSummaryOut(BaseModel):
    """理赔列表项。"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_id: UUID | None
    product_id: int | None
    claim_number: str | None
    claim_type: str
    amount: Decimal | None
    status: str
    status_message: str | None
    submitted_at: datetime
    updated_at: datetime
    policy_number: str | None = None
    product_name: str | None = None


class ClaimDetailOut(ClaimSummaryOut):
    """理赔详情。user_id 不进入对外响应。"""

    description: str | None


class ClaimPageOut(BaseModel):
    items: list[ClaimSummaryOut] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    page_size: int = 20


class ClaimGuideOut(BaseModel):
    """理赔指引：由条款检索结果组织，禁止模型编造。"""

    policy_id: UUID
    product_id: int
    steps: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)
    application_form_url: str | None = None
    sources: list[dict] = Field(default_factory=list)
