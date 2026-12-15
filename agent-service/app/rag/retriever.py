from langchain_milvus import Milvus
from pymilvus import Function, FunctionType

from app.core.config import settings
from app.core.logging import get_logger
from app.infra.database import AsyncSessionFactory

from .repository import ParentChunkRepository

logger = get_logger(__name__)


def create_reranker(query: str) -> Function:
    """创建 Milvus 服务端 SiliconFlow 重排函数。"""
    return Function(
        name="siliconflow_semantic_ranker",
        input_field_names=["text"],
        function_type=FunctionType.RERANK,
        params={
            "reranker": "model",
            "provider": "siliconflow",
            "model_name": "BAAI/bge-reranker-v2-m3",
            "queries": [query],
            "max_client_batch_size": 5,
            # 凭据由 Milvus 服务端 milvus.yaml 配置，不传明文 key。
        },
    )


class ParentChunkRetriever:
    def __init__(self, vector_store: Milvus):
        self._vector_store = vector_store
        logger.info("RAG Retriever 初始化完成")

    async def retrieve_with_scores(
        self,
        query: str,
        k: int,
        product_id: int,
        min_score: float | None = None,
    ) -> list[tuple]:
        """检索父块并返回重排分数；父块 TopK 固定控制在 3–5。"""
        top_k = max(3, min(int(k), 5))
        threshold = settings.rag.relevance_threshold if min_score is None else min_score
        child_k = max(top_k * 2, 8)

        scored_children = await self._vector_store.asimilarity_search_with_score(
            query,
            child_k,
            fetch_k=20,
            expr=f"product_id == {product_id}",
            reranker=create_reranker(query),
            timeout=settings.rag.timeout_seconds,
        )

        # 同一父块可能命中多个子块，保留最高重排分数。
        parent_scores: dict[str, float] = {}
        for child, raw_score in scored_children:
            parent_id = child.metadata.get("parent_id")
            if not parent_id:
                continue
            score = float(raw_score)
            parent_scores[parent_id] = max(parent_scores.get(parent_id, score), score)

        if not parent_scores:
            return []

        async with AsyncSessionFactory() as session:
            repository = ParentChunkRepository(session)
            parent_chunks = await repository.query_by_ids(list(parent_scores))

        parent_map = {str(parent.id): parent for parent in parent_chunks}
        result: list[tuple] = []
        for parent_id, score in parent_scores.items():
            parent = parent_map.get(parent_id)
            if parent is None:
                logger.warning("父块在数据库中不存在，已跳过", parent_id=parent_id)
                continue
            if score < threshold:
                continue
            result.append((parent, score))

        result.sort(key=lambda item: item[1], reverse=True)
        return result[:top_k]

    async def retrieve(self, query: str, k: int, product_id: int):
        """兼容原有调用，只返回父块。"""
        scored = await self.retrieve_with_scores(query, k, product_id)
        return [parent for parent, _ in scored]
