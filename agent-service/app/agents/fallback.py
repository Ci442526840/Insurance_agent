from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import Command

from app.agents.schemas import InsuranceAgentState

FALLBACK_LIMIT = 3


def _fallback_message(reason: str) -> str:
    if "模型" in reason or "识别失败" in reason:
        return (
            "抱歉，我暂时没能理解您的意思。您可以换一种说法，"
            "例如“我有哪些保单”“理赔审核到哪了”或“我想咨询保险方案”。"
        )
    return (
        "我还没确认您具体想咨询什么。请告诉我您是想查询保单、咨询理赔进度，"
        "还是了解保险方案？例如：“我有哪些保单”“CLM-DEMO-2026-0001 审核到哪了”。"
    )


async def fallback_node(state: InsuranceAgentState) -> dict[str, Any] | Command:
    """无法识别意图时追问；连续 3 次升级到人工。"""
    count = int(state.get("fallback_count", 0)) + 1
    if count >= FALLBACK_LIMIT:
        return Command(
            update={"fallback_count": count},
            goto="human_handoff",
        )

    return {
        "fallback_count": count,
        "messages": [AIMessage(content=_fallback_message(state.get("route_reason", "")))],
    }
