"""Agent 运行时上下文：承载当前登录用户身份，供工具注入使用。"""

from pydantic import BaseModel, Field


class InsuranceAgentContext(BaseModel):
    """随 invoke 顶层 context 参数传入，不进入 state，也不暴露给大模型。"""

    user_id: int = Field(gt=0, description="当前登录用户 ID，来自 JWT 或兼容请求头")
