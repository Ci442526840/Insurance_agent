from langchain_milvus import Milvus, BM25BuiltInFunction
from app.core.config import settings
from .embeddings import create_embeddings
from .pipeline import RagPipeline
from .retriever import ParentChunkRetriever
from app.core.logging import get_logger

logger = get_logger(__name__)

# 1.初始化向量模型
embeddings = create_embeddings()
# 2.初始化vector_store
vector_store = Milvus(
    embedding_function=embeddings,
    collection_name="insurance_collection",
    builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
    vector_field=["dense", "sparse"],
    connection_args={"uri": settings.rag.milvus_url},
    auto_id=True,
)
# 3.创建Pipeline
pipeline = RagPipeline(vector_store)
# 4.创建Retriever
retriever = ParentChunkRetriever(vector_store)


# 5.关闭资源
def close_rag() -> None:
    """关闭RAG组件"""
    pipeline.close()
    vector_store.client.close()
    logger.info("rag关闭成功✅️")


__all__ = ['pipeline', 'retriever', 'close_rag']
