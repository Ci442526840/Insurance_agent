from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from app.agents.schemas import InsuranceAgentState

HANDOFF_MESSAGE = "已为您转接人工服务。人工客服将继续核对您的问题，请稍候。"


def _latest_user_text(messages) -> str:
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return message.text
    return ""


async def human_node(state: InsuranceAgentState) -> dict[str, Any]:
    """生成转人工摘要与卡片；一期不创建工单表。"""
    reason = state.get("route_reason") or "用户需要人工服务"
    user_text = _latest_user_text(state.get("messages", [])).strip()
    summary = f"转人工原因：{reason}"
    if user_text:
        summary += f"\n用户问题：{user_text[:500]}"

    previous = state.get("active_workflow")
    return {
        "messages": [AIMessage(content=HANDOFF_MESSAGE)],
        "active_workflow": "human_handoff",
        "previous_workflow": previous if previous != "human_handoff" else state.get("previous_workflow"),
        "additional_info": [
            {
                "handoff": {
                    "status": "pending",
                    "reason": reason,
                    "summary": summary,
                }
            }
        ],
    }
