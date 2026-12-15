import re

from langchain.chat_models import init_chat_model
from langchain_core.messages import SystemMessage, HumanMessage

from app.core.config import settings
from .schemas import RouteResult
from typing import Literal
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """
你是保险商城智能客服的意图识别节点，请判断用户消息应该交给哪个工作流。

intent只能从以下选项中选择：
- recommendation_plan：保险产品咨询、产品条款、保险推荐、方案管理和投保咨询
- claim：保单查询、保单详情、报案、理赔责任、理赔材料、理赔流程和理赔进度
- human_handoff：投诉、高风险问题或用户明确要求人工服务
- chitchat：与保险业务无关的普通聊天
- fallback：无法判断用户意图

判断示例：
- “我要投诉”“转人工”“找人工客服” → human_handoff
- “那个东西怎么样”“这个怎么办”且缺少保险业务对象 → fallback
- “我有哪些保单”“查询我的保单” → claim
""".strip()


class IntentRouter:

    def __init__(self) -> None:
        # 初始化模型
        self.model = init_chat_model(
            model=settings.llm.model_name,
            model_provider=settings.llm.model_provider,
            base_url=settings.llm.base_url,
            api_key=settings.llm.api_key,
            extra_body=settings.llm.extra_body,
        )
        # 使模型输出带有设置好的结构
        self.structed_model = self.model.with_structured_output(RouteResult)

    async def route(
            self,
            query: str,  # 用户的提问
            context: str  # 历史对话的上下文，包括上一轮对话的工作流和ai回复的消息
    ):
        # 1.简单寒暄优先使用规则处理
        social_intent = match_social_intent(query)
        if social_intent:
            return response_by_social_intent(social_intent)
        if match_explicit_human_intent(query):
            return RouteResult(intent="human_handoff", reason="用户明确要求人工服务或提出投诉")
        if match_fallback_intent(query):
            return RouteResult(intent="fallback", reason="缺少可识别的保险业务对象")
        # 2.非寒暄消息，交给模型识别
        try:
            result = await self.structed_model.ainvoke([
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=f"历史对话信息：{context}\n用户本轮消息：{query}\n"),
            ])
            logger.info("模型意图识别完成", route_result=result)
            return result
        except Exception:
            logger.exception("模型意图识别失败")
            return RouteResult(
                intent="fallback",
                reason="模型意图识别失败",
            )


# 基于规则的识别是否为寒暄

# 寒暄类型枚举
SocialIntent = Literal["greeting", "thanks", "goodbye"]
# 寒暄的匹配规则
SOCIAL_PATTERNS = {
    "greeting": (
        r"(你|您)?好(呀|啊|哦)?",
        r"嗨",
        r"哈喽",
        r"hello",
        r"hi",
        r"在吗",
    ),
    "thanks": (
        r"谢谢(你|您)?",
        r"多谢(你|您)?",
        r"感谢(你|您)?",
        r"辛苦了",
    ),
    "goodbye": (
        r"再见",
        r"拜拜",
        r"先这样",
        r"没事了",
    ),
}
# 寒暄的固定回复
SOCIAL_RESPONSES = {
    "greeting": "您好，我是您的保险顾问，可以帮您咨询产品、推荐方案或办理理赔。",
    "thanks": "不客气，后续有保险问题可以随时问我。",
    "goodbye": "好的，后续需要帮助时随时联系我。",
}


def match_explicit_human_intent(message: str) -> bool:
    """明确投诉或人工诉求优先走规则，避免模型误分。"""
    normalized = normalize_message(message)
    return any(keyword in normalized for keyword in (
        "投诉", "转人工", "人工客服", "人工服务", "找人工", "我要人工", "要求人工",
    ))


def match_fallback_intent(message: str) -> bool:
    """文档场景中的保守模糊问法；不扩大规则范围。"""
    return normalize_message(message) in {
        "那个东西怎么样",
        "这个怎么办",
        "那个怎么弄",
        "这是什么",
    }


def normalize_message(message: str) -> str:
    """格式化消息，去掉无效字符"""

    return re.sub(r"[\s，。！？、,.!?~～]", "", message).lower()


def match_social_intent(message: str) -> SocialIntent | None:
    """基于规则匹配的路由"""

    normalized = normalize_message(message)
    for intent, patterns in SOCIAL_PATTERNS.items():
        if any(re.fullmatch(pattern, normalized) for pattern in patterns):
            return intent
    return None


def response_by_social_intent(intent: SocialIntent):
    """根据规则识别出的意图返回固定回复"""

    return SOCIAL_RESPONSES.get(intent)


# 直接创建对象可以直接使用
intent_router = IntentRouter()
