from typing import NotRequired

from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, SystemMessage
from langgraph.constants import START, END
from langgraph.graph import StateGraph

from .schemas import InsuranceAgentState
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SYSTEM_MESSAGE = """
你是保险智能客服，负责处理与保险业务无关的普通聊天。

要求：
1. 回复友好、自然，最多两句话。
2. 不假装有个人经历、情感、实时信息或外部能力。
3. 不回答医疗、法律、投资等高风险专业建议。
4. 每次回复都自然引导用户回到保险产品、投保或理赔业务。
5. 超出能力范围时，如实说明无法提供。
""".strip()

# 最大聊天次数
MAX_CHITCHAT_COUNT = 3


class ChitchatState(InsuranceAgentState):
    """闲聊子Agent状态"""

    # 当前聊天次数
    chitchat_count: NotRequired[int]


class ChitchatAgent:
    """闲聊子Agent"""

    def __init__(self) -> None:
        # 初始化模型
        self.model = init_chat_model(
            model=settings.llm.model_name,
            model_provider=settings.llm.model_provider,
            base_url=settings.llm.base_url,
            api_key=settings.llm.api_key,
            extra_body=settings.llm.extra_body,
        )

    async def chitchat(self, state: ChitchatState):
        # 获取子图中的聊天次数
        count = state.get("chitchat_count", 0)
        # 上一轮不是闲聊，则次数重置为0
        if state.get("previous_workflow") != "chitchat":
            count = 0
        logger.info("处理闲聊消息", chitchat_count=count)
        # 判断是否达到最大聊天次数
        if count >= MAX_CHITCHAT_COUNT:
            return {
                "messages": [
                    AIMessage("我主要协助处理保险产品、投保和理赔咨询，请告诉我想办理或了解的事项。")
                ]
            }
        # 调用ai
        response = await self.model.ainvoke([
            SystemMessage(content=SYSTEM_MESSAGE),
            *state["messages"]
        ])
        # 更新messages, 聊天次数+1
        return {
            "messages": [response],
            "chitchat_count": count + 1,
        }

    def build(self):
        # 创建builder
        builder = StateGraph(ChitchatState)
        # 设置节点
        builder.add_node("handle_chitchat", self.chitchat)
        # builder.add_edge(START, "handle_chitchat")
        # builder.add_edge("handle_chitchat", END)
        # 效果同上，简化写法
        builder.set_entry_point("handle_chitchat")
        builder.set_finish_point("handle_chitchat")

        # 使用父Graph提供的Checkpointer，保存子图私有状态
        return builder.compile(checkpointer=True)


def init_chitchat_agent():
    return ChitchatAgent().build()
