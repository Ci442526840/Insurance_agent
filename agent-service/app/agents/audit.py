import json
import re
import time
from functools import wraps
from typing import Any, Callable

from langgraph.errors import GraphInterrupt

from app.core.logging import get_logger

logger = get_logger(__name__)

_SENSITIVE_KEYS = {
    "phone", "mobile", "id_no", "id_number", "identity", "identity_no",
    "password", "token", "secret", "authorization", "credential",
}
_MASKED_BUSINESS_KEYS = {"policy_number", "claim_number", "application_no"}
_PHONE_PATTERN = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_ID_PATTERN = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")


def _mask_text(value: str) -> str:
    value = _PHONE_PATTERN.sub("*******", value)
    value = _ID_PATTERN.sub("*****************", value)
    return value if len(value) <= 200 else value[:197] + "..."


def sanitize_for_log(value: Any, key: str = "") -> Any:
    """递归脱敏，避免手机号、证件号、凭据等进入审计日志。"""
    lower_key = key.lower()
    if lower_key in _SENSITIVE_KEYS:
        return "***"
    if lower_key in _MASKED_BUSINESS_KEYS and value:
        text = str(value)
        return f"{text[:3]}***{text[-2:]}" if len(text) > 5 else "***"
    if isinstance(value, dict):
        return {
            str(k): sanitize_for_log(v, str(k))
            for k, v in list(value.items())[:30]
        }
    if isinstance(value, (list, tuple)):
        return [sanitize_for_log(item) for item in value[:20]]
    if isinstance(value, str):
        return _mask_text(value)
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return str(value)


def summarize_result(value: Any) -> dict[str, Any]:
    """只记录结果类型、数量与少量脱敏预览。"""
    if isinstance(value, dict):
        return {
            "type": "dict",
            "keys": sorted(value.keys())[:20],
            "counts": {
                key: len(item)
                for key, item in value.items()
                if isinstance(item, (list, tuple, dict))
            },
        }
    if isinstance(value, (list, tuple)):
        return {"type": "list", "count": len(value)}
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError):
            return {"type": "str", "length": len(value), "preview": sanitize_for_log(value)}
        return {"type": "json_str", "length": len(value), "result": summarize_result(parsed)}
    return {"type": type(value).__name__}


def audit_tool(tool_name: str) -> Callable:
    """异步工具审计装饰器；须放在 @tool 内层以保留工具签名。"""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            runtime = kwargs.get("runtime")
            user_id = getattr(getattr(runtime, "context", None), "user_id", None)
            parameters = sanitize_for_log({k: v for k, v in kwargs.items() if k != "runtime"})
            started = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
            except GraphInterrupt:
                logger.info(
                    "tool_audit",
                    tool=tool_name,
                    user_id=user_id,
                    parameters=parameters,
                    duration_ms=round((time.perf_counter() - started) * 1000, 2),
                    status="interrupted",
                )
                raise
            except Exception as exc:
                logger.warning(
                    "tool_audit",
                    tool=tool_name,
                    user_id=user_id,
                    parameters=parameters,
                    duration_ms=round((time.perf_counter() - started) * 1000, 2),
                    status="error",
                    error_type=type(exc).__name__,
                )
                raise
            logger.info(
                "tool_audit",
                tool=tool_name,
                user_id=user_id,
                parameters=parameters,
                duration_ms=round((time.perf_counter() - started) * 1000, 2),
                status="success",
                result=summarize_result(result),
            )
            return result

        return wrapper

    return decorator
