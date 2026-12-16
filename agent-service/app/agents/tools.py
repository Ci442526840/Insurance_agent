from decimal import Decimal

from fastapi.encoders import jsonable_encoder
from langchain_core.tools import tool
from langchain.tools import ToolRuntime
from langgraph.types import interrupt

from app.agents.audit import audit_tool
from app.core.config import settings
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.product.service import ProductService
from app.modules.product.models import Product
from app.modules.insurance_plan.service import InsurancePlanService
from app.modules.insurance_plan.schemas import PlanCreateIn

from app.rag import retriever

logger = get_logger(__name__)


@tool
@audit_tool("query_candidate_products")
async def query_candidate_products(
        categories: list[str],
        runtime: ToolRuntime,
        premium_min: Decimal | None = None,
        limit_per_category: int = 5,
):
    """
    根据险种和保费条件查询可用于推荐的候选保险产品。当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。
    """
    # user_id 由运行时上下文注入，不作为工具参数暴露给大模型
    user_id = runtime.context.user_id if runtime.context else None
    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products: list[Product] = await service.list_candidates(
            categories, premium_min, limit_per_category
        )
        return jsonable_encoder(products)


@tool
@audit_tool("retrieve_insurance_clause")
async def retrieve_insurance_clause(
        query: str,
        k: int,
        product_id: int,
        runtime: ToolRuntime,
):
    """
    根据查询问题和产品ID检索保险条款。若返回 need_refine=true，应结合用户问题改写 query 后再次调用本工具。

    Args:
        query: 需要从保险条款中查询的问题，可结合上下文改写。
        k: 返回的文档数量，实际父块 TopK 控制在 3–5。
        product_id: 保险产品ID。
    Returns:
        dict: sources、best_score、need_refine 与提示信息。
    """
    try:
        scored = await retriever.retrieve_with_scores(query, k, product_id)
    except Exception as exc:
        # 检索后端（Milvus/重排/向量）临时异常时降级返回，避免单个工具异常
        # 冒泡到图执行层，导致整条对话中断（用户侧表现为消息发出后无回复）。
        logger.error("条款检索失败，降级返回空结果", error_type=type(exc).__name__, error=str(exc)[:300])
        return {
            "sources": [],
            "best_score": 0.0,
            "need_refine": False,
            "message": "条款检索服务暂时不可用，请如实告知用户暂无法查询条款，不要编造条款内容。",
        }

    sources = [
        {
            "source_id": f"ref-{index:03d}",
            "section_path": chunk.section_path,
            "content": chunk.content,
            "score": round(score, 4),
        }
        for index, (chunk, score) in enumerate(scored, start=1)
    ]
    best_score = max((item["score"] for item in sources), default=0.0)
    return {
        "sources": sources,
        "best_score": best_score,
        "need_refine": not sources or best_score < settings.rag.refine_threshold,
        "message": "未检索到足够相关条款" if not sources else "已检索到相关条款",
    }


@tool
@audit_tool("save_insurance_plan")
async def save_insurance_plan(
        plan_name: str,
        items: list[dict],
        runtime: ToolRuntime,
        summary: str | None = None,
        insured_profile: dict | None = None,
        annual_premium_budget: Decimal | None = None,
):
    """
    保存用户确认后的保险组合方案。仅在用户明确同意保存后调用。

    Args:
        plan_name: 方案名称。
        items: 方案产品项列表，每项含 product_id、priority、recommendation_reason、annual_premium_budget。
        summary: 方案摘要。
        insured_profile: 被保人画像。
        annual_premium_budget: 年缴预算。
    """
    # user_id 由 Context 注入，绝不接受大模型传入
    if runtime.context is None:
        return "保存失败：无法获取当前用户身份"
    user_id = runtime.context.user_id

    # human-in-the-loop：保存前暂停等待用户确认。
    # LangGraph 在 resume 时重放本工具，此处的 interrupt 直接返回决策值，不会重复暂停。
    decision = interrupt({
        "plan": {
            "plan_name": plan_name,
            "summary": summary or "",
            "insured_profile": insured_profile or {},
            "annual_premium_budget": str(annual_premium_budget) if annual_premium_budget is not None else None,
            "items": items,
        },
        "confirm_info": "确认保存保险方案吗?",
        "action": ["approve", "reject"],
    })
    action = decision.get("action") if isinstance(decision, dict) else decision
    if action != "approve":
        reason = decision.get("reject_reason", "") if isinstance(decision, dict) else ""
        return f"用户未确认保存方案{('，原因：' + reason) if reason else ''}"

    payload = PlanCreateIn(
        plan_name=plan_name,
        summary=summary,
        insured_profile=insured_profile or {},
        annual_premium_budget=annual_premium_budget,
        items=items,
    )
    async with AsyncSessionFactory() as session:
        service = InsurancePlanService(session)
        saved = await service.create(user_id, payload)
    return f"方案已保存，ID: {saved.id}，共 {len(saved.items)} 个产品项"
