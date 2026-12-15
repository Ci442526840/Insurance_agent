from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings
from langchain_openai import OpenAIEmbeddings

from app.core.config import settings

# 占位符密钥：命中时直接失败，避免云端 Embedding 每次调用静默 401、检索永远为空。
_PLACEHOLDER_KEYS = {
    "",
    "replace-me",
    "your-siliconflow-key",
    "change-me",
    "changeme",
    "sk-xxxx",
    "sk-xxx",
}


def create_embeddings() -> Embeddings:
    """按配置创建本地 Ollama 或 OpenAI 兼容云端 Embedding。"""
    if settings.rag.embedding_provider.lower() == "openai":
        api_key = (settings.rag.embedding_api_key or "").strip()
        # 只拦截空值与明显占位符。不校验前缀：SiliconFlow 的 Key 可能是 pk- 或 sk- 开头，
        # 真实格式以控制台为准，前缀猜测会误伤合法密钥。
        if api_key.lower() in _PLACEHOLDER_KEYS:
            raise ValueError(
                "EMBEDDING_API_KEY 未配置或仍是占位符，云端向量调用会静默失败。"
                "请在服务器执行：python deploy/configure.py --siliconflow-key <你的Key>"
            )
        # bge-m3 等固定 1024 维模型不接受 dimensions 参数，故不发送该字段。
        return OpenAIEmbeddings(
            model=settings.rag.embedding_model,
            base_url=settings.rag.embedding_base_url,
            api_key=api_key,
            check_embedding_ctx_length=False,
        )
    return OllamaEmbeddings(
        model=settings.rag.embedding_model,
        base_url=settings.rag.ollama_base_url,
        dimensions=settings.rag.embedding_dimensions,
    )
