from langchain_core.messages import AIMessage, BaseMessage
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from .schemas import InsuranceAgentState
from .intent_router import intent_router
from .chichat import init_chitchat_agent
from .insurance_advisor import init_advisor_agent
from .claim_workflow import init_claim_workflow
from .handoff import human_node
from .fallback import fallback_node

# 意图识别节点
async def route_node(state: InsuranceAgentState):
    # 获取上一轮中的workflow,如果不存在则置空
    previous_workflow = state.get("active_workflow", "")
    # 获取用户问题
    messages = state["messages"]
    # 准备上下文
    previous_ai_message = find_previous_ai_message(messages)
    context = f"上一轮工作流：{previous_workflow}\n 上一轮AI回复：{previous_ai_message} "
    # 传入用户问题和上下文获取意图
    resIntent = await intent_router.route(messages[-1].text, context)
    # 如果结果是字符串，则是寒暄逻辑
    if (isinstance(resIntent, str)):
        return Command(
            update={
                "active_workflow": "chitchat",
                "previous_workflow": previous_workflow,
                "route_reason": "规则命中的寒暄",
                "fallback_count": 0,
                "messages": [AIMessage(content=resIntent)]
            },
            goto=END
        )
    # 非 fallback 意图视为识别成功，重置连续失败计数。
    fallback_count = (
        int(state.get("fallback_count", 0))
        if resIntent.intent == "fallback"
        else 0
    )
    return Command(
        update={
            "active_workflow": resIntent.intent,
            "previous_workflow": previous_workflow,
            "route_reason": resIntent.reason,
            "fallback_count": fallback_count,
        },
        goto=resIntent.intent
    )


def find_previous_ai_message(messages: list[BaseMessage]) -> str:
    """查找本轮用户消息之前最近一条可展示的AI回复"""

    for message in reversed(messages[:-1]):
        # 跳过非AIMessage
        if not isinstance(message, AIMessage):
            continue
        # 跳过工具消息
        if message.tool_calls:
            continue
        # 如果是正常AIMessage，直接返回
        if message.text:
            return message.text
    # 如果是空消息
    return ""


# 保险推荐节点
async def recommendation_node(state: InsuranceAgentState):
    return {"messages": [AIMessage("保险推荐方案工作流")]}


# 闲聊节点
async def chitchat_node(state: InsuranceAgentState):
    return {"messages": [AIMessage("闲聊工作流")]}


# 创建graph
async def init_orchestrator(checkpointer):
    builder = StateGraph(InsuranceAgentState)

    builder.add_node("route", route_node)
    builder.add_node("recommendation_plan", init_advisor_agent())
    builder.add_node("claim", init_claim_workflow())
    builder.add_node("chitchat", init_chitchat_agent())
    builder.add_node("human_handoff", human_node)
    builder.add_node("fallback", fallback_node)

    builder.add_edge(START, "route")
    builder.add_edge("recommendation_plan", END)
    builder.add_edge("claim", END)
    builder.add_edge("chitchat", END)
    builder.add_edge("human_handoff", END)
    builder.add_edge("fallback", END)

    return builder.compile(checkpointer=checkpointer)
