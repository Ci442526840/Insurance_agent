from typing import Any, Literal, NotRequired

from langgraph.graph import MessagesState
from pydantic import BaseModel, Field

# 路由意图常量
Intent = Literal[
    "chitchat",  # 闲聊
    "recommendation_plan",  # 推荐计划
    "claim",  # 索赔
    "human_handoff",  # 人工转接
    "fallback"  # 其他错误处理
]

# 约束模型输出的结构
class RouteResult(BaseModel):
    """意图识别结果"""

    intent: Intent = Field(description="本轮消息应该进入的工作流")
    reason: str = Field(description="判断该意图的理由")


class InsuranceAgentState(MessagesState):
    """保险顾问的主graph状态"""

    previous_workflow: NotRequired[Intent]
    active_workflow: NotRequired[Intent]
    # 意图识别理由，供 fallback 生成带示例的追问
    route_reason: NotRequired[str]
    # 附加信息（保单卡片、条款引用、方案项等），由子图写入
    additional_info: NotRequired[list[dict[str, Any]]]
    # 连续无法识别意图的次数，达到阈值后转人工
    fallback_count: NotRequired[int]

