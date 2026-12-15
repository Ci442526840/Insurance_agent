from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PlanItemIn(BaseModel):
    """方案项入参，由大模型生成，绝不包含 user_id。"""

    product_id: int = Field(gt=0)
    annual_premium_budget: Decimal | None = Field(default=None, ge=0)
    recommendation_reason: str | None = None
    priority: int = Field(default=1, ge=1)


class PlanCreateIn(BaseModel):
    """方案入参：大模型只提供业务字段，user_id 由 Context 注入。"""

    plan_name: str = Field(min_length=1, max_length=120)
    summary: str | None = None
    insured_profile: dict = Field(default_factory=dict)
    annual_premium_budget: Decimal | None = Field(default=None, ge=0)
    items: list[PlanItemIn] = Field(default_factory=list, min_length=1)


class PlanItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    plan_id: UUID
    product_id: int
    priority: int
    recommendation_reason: str | None
    annual_premium_budget: Decimal | None
    status: str


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    plan_name: str
    summary: str | None
    insured_profile: dict
    annual_premium_budget: Decimal | None
    budget_note: str | None
    version: int
    status: str
    items: list[PlanItemOut] = Field(default_factory=list)
