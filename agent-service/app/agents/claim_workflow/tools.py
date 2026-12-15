import json

from langchain.tools import ToolRuntime
from langchain_core.tools import tool

from app.agents.audit import audit_tool
from app.agents.context import InsuranceAgentContext
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory
from app.modules.claim.service import ClaimService
from app.modules.policy.service import PolicyService

logger = get_logger(__name__)


def _require_user_id(runtime: ToolRuntime[InsuranceAgentContext]) -> int:
    """用户身份只来自运行时 Context，不能由大模型参数提供。"""
    if runtime.context is None:
        raise RuntimeError("缺少理赔工具所需的用户上下文")
    return runtime.context.user_id


def _dumps(payload: dict) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str)


@tool
@audit_tool("query_user_policies")
async def query_user_policies(
    runtime: ToolRuntime[InsuranceAgentContext],
    policy_number: str | None = None,
) -> str:
    """查询当前用户的保单；user_id 从 Context 注入，不作为工具参数暴露。"""
    user_id = _require_user_id(runtime)
    try:
        async with AsyncSessionFactory() as session:
            service = PolicyService(session)
            if policy_number:
                policy = await service.get_owned_by_number(policy_number, user_id)
                return _dumps({"policies": [policy.model_dump(mode="json")]})
            page = await service.list_by_user(user_id, page=1, page_size=20)
            return _dumps({"policies": [item.model_dump(mode="json") for item in page.items]})
    except NotFoundError:
        return _dumps({"error": "not_found", "message": "未找到该保单"})
    except Exception:
        logger.exception("query_user_policies 执行失败")
        return _dumps({"error": "query_failed", "message": "保单查询暂时失败，请稍后重试"})


@tool
@audit_tool("query_user_claims")
async def query_user_claims(
    runtime: ToolRuntime[InsuranceAgentContext],
    claim_number: str | None = None,
    policy_number: str | None = None,
    limit: int = 10,
) -> str:
    """查询当前用户的理赔记录或进度；user_id 从 Context 注入。"""
    user_id = _require_user_id(runtime)
    try:
        async with AsyncSessionFactory() as session:
            service = ClaimService(session)
            if claim_number:
                claim = await service.get_owned_by_number(claim_number, user_id)
                return _dumps({"claims": [claim.model_dump(mode="json")]})
            policy_id = None
            if policy_number:
                policy = await PolicyService(session).get_owned_by_number(
                    policy_number, user_id
                )
                policy_id = policy.id
            page = await service.list_by_user(
                user_id,
                policy_id=policy_id,
                page=1,
                page_size=max(1, min(limit, 50)),
            )
            return _dumps({"claims": [item.model_dump(mode="json") for item in page.items]})
    except NotFoundError:
        return _dumps({"error": "not_found", "message": "未找到对应的保单或理赔记录"})
    except Exception:
        logger.exception("query_user_claims 执行失败")
        return _dumps({"error": "query_failed", "message": "理赔查询暂时失败，请稍后重试"})


@tool
@audit_tool("retrieve_claim_guide")
async def retrieve_claim_guide(
    runtime: ToolRuntime[InsuranceAgentContext],
    product_id: int,
    claim_type: str | None = None,
) -> str:
    """按产品检索理赔流程、材料清单与申请表链接；user_id 从 Context 注入。"""
    user_id = _require_user_id(runtime)
    try:
        async with AsyncSessionFactory() as session:
            # product_id 由模型提供，必须先确认当前用户拥有该产品的保单。
            policies = await PolicyService(session).list_by_user(
                user_id, page=1, page_size=100
            )
            owned = [item for item in policies.items if item.product_id == product_id]
            if not owned:
                return _dumps({"error": "forbidden", "message": "未找到可查询的对应保单"})
            policy = next((item for item in owned if item.status == "active"), owned[0])
            guide = await ClaimService(session).get_claim_guide(policy.id, user_id)
            return _dumps({"guide": guide.model_dump(mode="json")})
    except NotFoundError:
        return _dumps({"error": "not_found", "message": "未找到可查询的对应保单"})
    except Exception:
        logger.exception("retrieve_claim_guide 执行失败")
        return _dumps({"error": "retrieval_failed", "message": "理赔指引检索暂时失败，请稍后重试"})


CLAIM_TOOLS = [
    query_user_policies,
    query_user_claims,
    retrieve_claim_guide,
]
