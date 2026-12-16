from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.config import settings
from app.core.logging import get_logger
from app.agents.context import InsuranceAgentContext
from app.agents.middleware import ContextTrimMiddleware
from app.agents.tools import (
    query_candidate_products,
    retrieve_insurance_clause,
    save_insurance_plan,
)

logger = get_logger(__name__)

SYSTEM_PROMPT = """
你是“安心保”的智能保险顾问。
- 你需要使用专业、准确、容易理解的语言回答用户的保险问题。
- 当信息不足时，应先向用户追问，形成用户画像。
- 给用户推荐保险方案时，必须先查询候选产品，根据用户画像，推荐合适的保险组合，再调用 save_insurance_plan 工具保存方案。该工具会暂停等待用户确认，这是正常流程，不要因为暂停而改变回答。
- 回答保险产品的条款问题时，必须先调用 retrieve_insurance_clause 查询对应产品的保险条款，再根据检索结果回答。
- 如果工具返回 need_refine=true 或结果不足，应结合用户问题改写查询词后再次调用 retrieve_insurance_clause，直到获得足够相关的条款；不要强行回答。
- 你的回答必须是基于检索到的保险条款，不要编造保险条款中没有的信息。如果没有相关条款，如实告知用户。
- 引用条款内容时，必须在对应句子末尾标注来源编号，格式为 [ref-001]、[ref-002] 等，编号必须使用工具返回的 sources 中的 source_id，不得编造或改动编号。一条回答引用多个来源时逐一标注。
- 回答要简短、精确，不要长篇大论。
"""


def init_advisor_agent():
    """初始化保险顾问Agent"""

    # 1.初始化模型
    model = init_chat_model(
        model=settings.llm.model_name,
        model_provider=settings.llm.model_provider,
        base_url=settings.llm.base_url,
        api_key=settings.llm.api_key,
        extra_body=settings.llm.extra_body
    )

    # 2.创建Agent
    agent = create_agent(
        model=model,
        tools=[query_candidate_products, retrieve_insurance_clause, save_insurance_plan],
        system_prompt=SYSTEM_PROMPT,
        context_schema=InsuranceAgentContext,
        middleware=[ContextTrimMiddleware()],
        checkpointer=True
    )
    logger.info("保险顾问Agent初始化成功~✅️")
    return agent
