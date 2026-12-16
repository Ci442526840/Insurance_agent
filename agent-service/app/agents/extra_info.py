"""从 Agent 工具消息还原前端卡片所需的结构化附加信息。

顾问 Agent（create_agent）的工具只把结果交给模型用于作答，不会写入
state.additional_info，导致前端的条款角标、产品卡片拿不到数据。本模块
统一从图最终 messages 的 ToolMessage 中提取这些数据，供 SSE 流式接口与
会话历史接口共用。
"""

import json
from typing import Any

from langchain_core.messages import HumanMessage, ToolMessage


def _parse_payload(content: Any) -> Any:
    """兼容 ToolMessage.content 为对象、列表或 JSON 字符串三种形态。"""
    if isinstance(content, (dict, list)):
        return content
    if isinstance(content, str):
        try:
            return json.loads(content)
        except (TypeError, ValueError):
            return None
    return None


def collect_tool_extras(messages: list[Any] | None) -> dict[str, Any]:
    """仅扫描本轮（最后一条用户消息之后）的工具消息，提取附加信息。"""
    all_messages = messages or []
    last_human = -1
    for index, message in enumerate(all_messages):
        if isinstance(message, HumanMessage):
            last_human = index
    window = all_messages[last_human + 1:] if last_human >= 0 else all_messages

    clause_sources: list[dict[str, Any]] = []
    products: list[dict[str, Any]] = []

    for message in window:
        if not isinstance(message, ToolMessage):
            continue
        name = getattr(message, "name", "") or ""
        payload = _parse_payload(message.content)
        if payload is None:
            continue

        if name == "retrieve_insurance_clause" and isinstance(payload, dict):
            for item in payload.get("sources") or []:
                if isinstance(item, dict) and item.get("source_id"):
                    clause_sources.append(item)

        elif name == "query_candidate_products":
            rows = payload if isinstance(payload, list) else None
            if rows is None and isinstance(payload, dict):
                rows = payload.get("products")
            for row in rows or []:
                if not isinstance(row, dict):
                    continue
                product_id = row.get("product_id") or row.get("id")
                if product_id is None:
                    continue
                # 候选产品本身不属于某个已保存方案，补虚拟 status/plan_id/id，
                # 让前端渲染出「去投保」入口；支付为纯前端演示，不涉及真实方案项。
                products.append({
                    "product_id": product_id,
                    "id": f"demo-item-{product_id}",
                    "plan_id": f"demo-plan-{product_id}",
                    "status": "uninsured",
                    "name": row.get("name") or row.get("product_name"),
                    "category": row.get("category"),
                    "image_url": row.get("image_url"),
                    "description": row.get("description"),
                    "highlights": row.get("highlights"),
                    "min_premium": row.get("min_premium"),
                    "annual_premium_budget": row.get("annual_premium_budget"),
                    "insurer": row.get("insurer"),
                })

    extra: dict[str, Any] = {}
    if clause_sources:
        seen: set[str] = set()
        unique = []
        for item in clause_sources:
            source_id = str(item["source_id"])
            if source_id in seen:
                continue
            seen.add(source_id)
            unique.append(item)
        extra["clause_sources"] = unique
    if products:
        extra["candidate_products"] = products
    return extra


def merge_extras(state_extra: Any, tool_extras: dict[str, Any]) -> dict[str, Any] | None:
    """合并子图写入的附加信息与工具提取结果，前者优先。"""
    merged: dict[str, Any] = {}
    if isinstance(state_extra, list):
        for item in state_extra:
            if isinstance(item, dict):
                merged.update(item)
    elif isinstance(state_extra, dict):
        merged.update(state_extra)
    for key, value in tool_extras.items():
        merged.setdefault(key, value)
    return merged or None
