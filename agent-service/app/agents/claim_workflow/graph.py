import json
import re
from typing import Any, Literal
from uuid import uuid4

from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from app.agents.claim_workflow.state import ClaimSlots, ClaimState
from app.agents.claim_workflow.tools import CLAIM_TOOLS
from app.agents.context_utils import messages_to_context
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_ANALYZE_PROMPT = """
你是理赔工作流的槽位抽取器。只根据用户本轮消息抽取信息，不要回答业务问题。
requested_tool 只能选择：
- query_user_policies：查询保单列表或保单详情
- query_user_claims：查询理赔记录或理赔进度
- retrieve_claim_guide：咨询理赔流程、材料或申请表
如果用户只是追问已有结果且没有明确要求重新查询，requested_tool 返回 null。
不要编造保单号、理赔号或产品 ID；上下文中没有明确依据时返回 null。
""".strip()

_ANSWER_PROMPT = """
你是“安心保”的理赔咨询助手。只能基于提供的保单、理赔记录和条款引用回答。
要求：
1. 不承诺赔付，不解释条款中没有的责任，不编造材料、流程或链接。
2. 查询理赔进度时必须给出 claim_number、status 和 status_message。
3. 理赔指引优先使用 steps、materials、application_form_url；没有检索到时明确说明。
4. 回答简短、清楚，必要时列出关键信息。
5. 如果工具返回错误，如实说明暂时无法查询，不要假装成功。
""".strip()

_analyzer_model = None
_answer_model = None


def _get_models():
    global _analyzer_model, _answer_model
    if _analyzer_model is None:
        model = init_chat_model(
            model=settings.llm.model_name,
            model_provider=settings.llm.model_provider,
            base_url=settings.llm.base_url,
            api_key=settings.llm.api_key,
            extra_body=settings.llm.extra_body,
        )
        _analyzer_model = model.with_structured_output(ClaimSlots)
        _answer_model = model
    return _analyzer_model, _answer_model


def _latest_user_text(messages) -> str:
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return message.text
    return ""


def _rule_slots(text: str, previous: dict[str, Any]) -> ClaimSlots:
    """模型抽取失败时的保守规则兜底。"""
    policy_number = None
    claim_number = None
    policy_match = re.search(r"POL-[A-Z0-9-]+", text, re.IGNORECASE)
    claim_match = re.search(r"CLM-[A-Z0-9-]+", text, re.IGNORECASE)
    if policy_match:
        policy_number = policy_match.group(0).upper()
    if claim_match:
        claim_number = claim_match.group(0).upper()

    requested_tool = None
    if "理赔" in text and any(k in text for k in ("怎么", "如何", "流程", "材料", "申请表")):
        requested_tool = "retrieve_claim_guide"
    elif "理赔" in text and any(k in text for k in ("进度", "到哪", "审核", "记录", "理赔号")):
        requested_tool = "query_user_claims"
    elif "保单" in text and any(k in text for k in ("哪些", "查询", "详情", "保单号")):
        requested_tool = "query_user_policies"

    return ClaimSlots(
        requested_tool=requested_tool,
        policy_number=policy_number or previous.get("policy_number"),
        claim_number=claim_number or previous.get("claim_number"),
        product_id=previous.get("product_id"),
        query=text,
    )


def _build_tool_call(slots: dict[str, Any]) -> dict[str, Any] | None:
    """把槽位转成 ToolNode 可执行的 AIMessage.tool_calls。"""
    name = slots.get("requested_tool")
    if name == "query_user_policies":
        args = {"policy_number": slots["policy_number"]} if slots.get("policy_number") else {}
    elif name == "query_user_claims":
        args = {}
        if slots.get("claim_number"):
            args["claim_number"] = slots["claim_number"]
        elif slots.get("policy_number"):
            args["policy_number"] = slots["policy_number"]
    elif name == "retrieve_claim_guide" and slots.get("product_id"):
        args = {"product_id": slots["product_id"]}
        if slots.get("claim_type"):
            args["claim_type"] = slots["claim_type"]
    else:
        return None
    return {"name": name, "args": args, "id": f"claim-{uuid4()}"}


async def analyze(state: ClaimState) -> dict[str, Any]:
    """抽取理赔槽位；从其他工作流进入时清空旧槽位。"""
    previous = state.get("claim_slots", {})
    if state.get("previous_workflow") != "claim":
        previous = {}

    text = _latest_user_text(state.get("messages", []))
    if not text:
        return {
            "claim_slots": previous,
            "matched_policies": state.get("matched_policies", []),
            "matched_claims": state.get("matched_claims", []),
            "clause_sources": state.get("clause_sources", []),
            "need_human": False,
        }

    known_policies = [
        {"policy_number": item.get("policy_number"), "product_id": item.get("product_id")}
        for item in state.get("matched_policies", [])
    ]
    try:
        analyzer, _ = _get_models()
        extracted = await analyzer.ainvoke(
            [
                SystemMessage(content=_ANALYZE_PROMPT),
                HumanMessage(
                    content=json.dumps(
                        {
                            "用户本轮消息": text,
                            "已有槽位": previous,
                            "已知保单": known_policies,
                        },
                        ensure_ascii=False,
                    )
                ),
            ]
        )
    except Exception:
        logger.exception("理赔槽位抽取失败，使用规则兜底")
        extracted = _rule_slots(text, previous)

    slots = dict(previous)
    for key in ("policy_number", "claim_number", "product_id", "claim_type", "query"):
        value = getattr(extracted, key, None)
        if value is not None:
            slots[key] = value
    slots["requested_tool"] = extracted.requested_tool

    if slots.get("requested_tool") == "retrieve_claim_guide" and not slots.get("product_id"):
        product_ids = {item.get("product_id") for item in known_policies if item.get("product_id")}
        if len(product_ids) > 1:
            active_ids = {
                item.get("product_id")
                for item in state.get("matched_policies", [])
                if item.get("status") == "active" and item.get("product_id")
            }
            if len(active_ids) == 1:
                product_ids = active_ids
        if len(product_ids) == 1:
            slots["product_id"] = next(iter(product_ids))

    update: dict[str, Any] = {
        "claim_slots": slots,
        "matched_policies": state.get("matched_policies", []),
        "matched_claims": state.get("matched_claims", []),
        "clause_sources": state.get("clause_sources", []),
        "need_human": False,
    }
    tool_call = _build_tool_call(slots)
    if tool_call:
        update["messages"] = [AIMessage(content="", tool_calls=[tool_call])]
    return update


def should_use_tools(state: ClaimState) -> Literal["tools", "answer"]:
    """按槽位决定是否调用工具。"""
    slots = state.get("claim_slots") or {}
    requested_tool = slots.get("requested_tool")
    if requested_tool == "retrieve_claim_guide" and not slots.get("product_id"):
        return "answer"
    if requested_tool in {
        "query_user_policies",
        "query_user_claims",
        "retrieve_claim_guide",
    }:
        return "tools"
    return "answer"


def _collect_tool_results(messages) -> dict[str, Any]:
    """解析本轮 ToolMessage，更新结构化结果与条款引用。"""
    last_human_index = -1
    for index, message in enumerate(messages):
        if isinstance(message, HumanMessage):
            last_human_index = index

    policies: list[dict[str, Any]] = []
    claims: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    tool_results: list[dict[str, Any]] = []
    for message in messages[last_human_index + 1:]:
        if not isinstance(message, ToolMessage):
            continue
        try:
            payload = json.loads(message.content)
        except (TypeError, ValueError):
            continue
        if not isinstance(payload, dict):
            continue
        tool_results.append(payload)
        if isinstance(payload.get("policies"), list):
            policies.extend(payload["policies"])
        if isinstance(payload.get("claims"), list):
            claims.extend(payload["claims"])
        if isinstance(payload.get("guide"), dict):
            sources.extend(payload["guide"].get("sources", []))
    return {
        "policies": policies,
        "claims": claims,
        "clause_sources": sources,
        "tool_results": tool_results,
    }


def _fallback_answer(collected: dict[str, Any], slots: dict[str, Any]) -> str:
    policies = collected["policies"]
    claims = collected["claims"]
    if policies:
        lines = [f"已为您查询到 {len(policies)} 张保单："]
        lines.extend(
            f"- {item.get('policy_number')}：{item.get('product_name') or item.get('product_id')}，状态 {item.get('status')}"
            for item in policies
        )
        return "\n".join(lines)
    if claims:
        lines = [f"已为您查询到 {len(claims)} 条理赔记录："]
        lines.extend(
            f"- {item.get('claim_number')}：状态 {item.get('status')}，{item.get('status_message') or '暂无状态说明'}"
            for item in claims
        )
        return "\n".join(lines)
    if collected["tool_results"]:
        return "暂时无法完成查询，请稍后重试。"
    if slots.get("requested_tool") == "retrieve_claim_guide":
        return "请先告诉我需要查询哪张保单的理赔指引。"
    return "请告诉我您要查询保单、理赔进度，还是咨询理赔流程和材料。"


async def answer(state: ClaimState) -> dict[str, Any]:
    """基于结构化数据与条款引用生成理赔回复。"""
    collected = _collect_tool_results(state.get("messages", []))
    policies = collected["policies"] or state.get("matched_policies", [])
    claims = collected["claims"] or state.get("matched_claims", [])
    sources = collected["clause_sources"] or state.get("clause_sources", [])
    slots = state.get("claim_slots", {})

    context = {
        "用户问题": _latest_user_text(state.get("messages", [])),
        "最近对话": messages_to_context(state.get("messages", [])),
        "槽位": slots,
        "保单": policies,
        "理赔记录": claims,
        "条款引用": sources,
        "工具结果": collected["tool_results"],
    }
    try:
        _, model = _get_models()
        response = await model.ainvoke(
            [
                SystemMessage(content=_ANSWER_PROMPT),
                HumanMessage(content=json.dumps(context, ensure_ascii=False, default=str)),
            ]
        )
        content = response.text or _fallback_answer(collected, slots)
    except Exception:
        logger.exception("理赔回答生成失败，使用结构化兜底")
        content = _fallback_answer(collected, slots)

    additional_info: list[dict[str, Any]] = []
    if policies:
        additional_info.append({"policies": policies})
    if claims:
        additional_info.append({"claims": claims})
    if sources:
        additional_info.append({"clause_sources": sources})

    return {
        "messages": [AIMessage(content=content)],
        "matched_policies": policies,
        "matched_claims": claims,
        "clause_sources": sources,
        "additional_info": additional_info,
    }


def init_claim_workflow(checkpointer: BaseCheckpointSaver | None = None):
    """构建 ClaimWorkflow 子图；挂载父图时复用父图 Checkpointer。"""
    builder = StateGraph(ClaimState)
    builder.add_node("analyze", analyze)
    builder.add_node("tools", ToolNode(CLAIM_TOOLS))
    builder.add_node("answer", answer)

    builder.add_edge(START, "analyze")
    builder.add_conditional_edges(
        "analyze",
        should_use_tools,
        {"tools": "tools", "answer": "answer"},
    )
    builder.add_edge("tools", "answer")
    builder.add_edge("answer", END)

    return builder.compile(checkpointer=checkpointer or True)
