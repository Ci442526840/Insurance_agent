from pathlib import Path

from pydantic import Field, computed_field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict

# 以当前文件为基准，找向上2级的父目录，也就是项目的根目录
APP_ROOT = Path(__file__).resolve().parents[2]


class EnvSettings(BaseSettings):
    """公共settings，配置.env文件位置"""
    model_config = SettingsConfigDict(
        env_file=(APP_ROOT / ".env",),
        env_file_encoding="utf-8",
        extra="ignore",  # settings中未定义的字段被忽略
    )


class AppSettings(EnvSettings):
    """应用相关设置"""
    name: str = Field(alias="APP_NAME")
    host: str = Field(alias="APP_HOST", default="127.0.0.1")
    port: int = Field(alias="APP_PORT", default=8001)
    debug: bool = Field(alias="APP_DEBUG", default=True, description="是否开启FastAPI的DEBUG模式")


class DatabaseSettings(EnvSettings):
    """数据库相关设置"""

    host: str = Field(alias="DB_HOST", default="localhost")
    port: int = Field(alias="DB_PORT", default=5432)
    name: str = Field(alias="DB_NAME", default="insurance")
    user: str = Field(alias="DB_USER", default="insurance")
    password: str = Field(alias="DB_PASSWORD", default="insurance123")
    echo: bool = Field(alias="DB_ECHO", default=False)
    pool_size: int = Field(alias="DB_POOL_SIZE", default=5)
    max_overflow: int = Field(alias="DB_MAX_OVERFLOW", default=10)
    pool_timeout: int = Field(alias="DB_POOL_TIMEOUT", default=30)
    pool_recycle: int = Field(alias="DB_POOL_RECYCLE", default=1800)

    def build_url(self, scheme: str) -> str:
        return PostgresDsn.build(
            scheme=scheme,
            host=self.host,
            port=self.port,
            username=self.user,
            password=self.password,
            path=self.name,
        ).encoded_string()

    @computed_field
    @property
    def url(self) -> str:
        return self.build_url("postgresql+asyncpg")

    @computed_field
    @property
    def checkpoint_url(self) -> str:
        return self.build_url("postgresql")


class LLMSettings(EnvSettings):
    """模型相关配置"""
    api_key: str = Field(alias="DASHSCOPE_API_KEY")
    model_name: str = Field(alias="DASHSCOPE_MODEL_NAME")
    model_provider: str = Field(alias="DASHSCOPE_MODEL_PROVIDER")
    base_url: str | None = Field(alias="DASHSCOPE_BASE_URL", default=None)

    @property
    def extra_body(self) -> dict | None:
        """DeepSeek 关闭思考；其他 OpenAI 兼容服务不发送该参数。"""
        if self.model_provider.lower() == "deepseek":
            return {"thinking": {"type": "disabled"}}
        return None


class LoggingSettings(EnvSettings):
    """日志相关配置"""
    level: str = Field(alias="LOGGING_LEVEL", default="INFO")  # 可选值：DEBUG、INFO、WARNING、ERROR、CRITICAL

class AgentSettings(EnvSettings):
    """Agent 上下文与流式运行参数。"""

    context_max_tokens: int = Field(alias="AGENT_CONTEXT_MAX_TOKENS", default=6000)
    sse_heartbeat_seconds: int = Field(alias="SSE_HEARTBEAT_SECONDS", default=15)


class SecuritySettings(EnvSettings):
    """认证相关设置"""

    jwt_secret: str = Field(
        alias="JWT_SECRET",
        default="dev-only-secret-change-me",
        description="JWT 签名密钥，生产环境必须通过环境变量覆盖",
    )
    jwt_algorithm: str = Field(alias="JWT_ALGORITHM", default="HS256")
    jwt_expire_minutes: int = Field(alias="JWT_EXPIRE_MINUTES", default=60 * 24)
    # 过渡期兼容：允许使用 x-user-id 请求头。生产环境应设为 false。
    allow_header_fallback: bool = Field(alias="AUTH_ALLOW_HEADER_FALLBACK", default=True)


class RAGSettings(EnvSettings):
    """RAG相关配置"""
    mineru_token: str = Field(alias="MINERU_TOKEN",default="")
    milvus_host: str = Field(alias="MILVUS_HOST", default="127.0.0.1")
    milvus_port: int = Field(alias="MILVUS_PORT", default=19530)
    # 硅基流动 API key，用于 Milvus 服务端调用免费重排模型 BAAI/bge-reranker-v2-m3
    siliconflow_api_key: str = Field(alias="SILICONFLOW_API_KEY", default="")
    top_k: int = Field(alias="RAG_TOP_K", default=5)
    relevance_threshold: float = Field(alias="RAG_RELEVANCE_THRESHOLD", default=0.10)
    refine_threshold: float = Field(alias="RAG_REFINE_THRESHOLD", default=0.35)
    timeout_seconds: float = Field(alias="RAG_TIMEOUT_SECONDS", default=10.0)
    embedding_provider: str = Field(alias="EMBEDDING_PROVIDER", default="ollama")
    embedding_base_url: str | None = Field(alias="EMBEDDING_BASE_URL", default=None)
    embedding_api_key: str | None = Field(alias="EMBEDDING_API_KEY", default=None)
    embedding_model: str = Field(alias="EMBEDDING_MODEL", default="qwen3-embed")
    embedding_dimensions: int = Field(alias="EMBEDDING_DIMENSIONS", default=1024)
    ollama_base_url: str = Field(alias="OLLAMA_BASE_URL", default="http://127.0.0.1:11434")


    @computed_field
    @property
    def milvus_url(self) -> str:
        return f"http://{self.milvus_host}:{self.milvus_port}"

class Settings(BaseSettings):
    app: AppSettings = Field(default_factory=AppSettings)
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    agent: AgentSettings = Field(default_factory=AgentSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    rag: RAGSettings = Field(default_factory=RAGSettings)


# 项目启动直接初始化
settings = Settings()
