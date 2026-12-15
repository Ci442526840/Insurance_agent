from typing import Any, Literal, NotRequired

from pydantic import BaseModel, Field

from app.agents.schemas import InsuranceAgentState


class ClaimSlots(BaseModel):
    """理赔槽位结构化输出。"""

    requested_tool: Literal[
        "query_user_policies",
        "query_user_claims",
        "retrieve_claim_guide",
    ] | None = Field(default=None, description="本轮需要调用的理赔工具")
    policy_number: str | None = Field(default=None, description="用户明确提到的保单号")
    claim_number: str | None = Field(default=None, description="用户明确提到的理赔号")
    product_id: int | None = Field(default=None, gt=0, description="用户明确提到的产品 ID")
    claim_type: Literal["medical", "accident", "critical_illness", "life"] | None = None
    query: str | None = Field(default=None, description="用于条款检索的理赔问题")


class ClaimState(InsuranceAgentState):
    """理赔子图状态；字段均可由 Checkpointer 持久化。"""

    claim_slots: NotRequired[dict[str, Any]]
    matched_policies: NotRequired[list[dict[str, Any]]]
    matched_claims: NotRequired[list[dict[str, Any]]]
    clause_sources: NotRequired[list[dict[str, Any]]]
    need_human: NotRequired[bool]
