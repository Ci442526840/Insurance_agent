from decimal import Decimal
from uuid import UUID

from pydantic import ConfigDict
from sqlalchemy import JSON, BigInteger, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class InsurancePlan(Base, CreateAtMixin, UpdateAtMixin):
    """用户保险组合方案"""

    __tablename__ = "insurance_plans"
    model_config = ConfigDict(from_attributes=True)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    plan_name: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    insured_profile: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    annual_premium_budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    budget_note: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(30), default="uninsured", server_default="uninsured")


class InsurancePlanItem(Base, CreateAtMixin, UpdateAtMixin):
    """方案中的产品项"""

    __tablename__ = "insurance_plan_items"
    model_config = ConfigDict(from_attributes=True)

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    plan_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("insurance_plans.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"), nullable=False)
    priority: Mapped[int] = mapped_column(nullable=False, default=1)
    recommendation_reason: Mapped[str | None] = mapped_column(Text)
    annual_premium_budget: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(String(30), default="uninsured", server_default="uninsured")
