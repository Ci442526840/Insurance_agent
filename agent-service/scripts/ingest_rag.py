"""构建 RAG 知识库：加载所有保险产品，解析条款并写入向量库与数据库。

用法（在项目根目录 agent-service 下）：
    .venv/Scripts/python.exe scripts/ingest_rag.py
"""

import asyncio
import sys
from pathlib import Path

# 支持从任意工作目录执行：保证可以 import app 包
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_milvus import BM25BuiltInFunction, Milvus
from app.core.config import settings
from app.rag.embeddings import create_embeddings
from app.infra.database import AsyncSessionFactory, close_database
from app.modules.product.service import ProductService
from app.rag.pipeline import RagPipeline


async def list_all_products(service: ProductService, page_size: int = 100):
    """分页查询全部产品，避免 list_products 默认只返回第一页。"""
    products = []
    page = 1
    while True:
        result = await service.list_products(page=page, page_size=page_size)
        products.extend(result.items)
        if not result.items or page * page_size >= result.total:
            break
        page += 1
    return products


async def main() -> None:
    # 1. 初始化 Embedding 模型
    embeddings = create_embeddings()

    # 2. 初始化 Milvus VectorStore，自动创建 Collection
    vector_store = Milvus(
        embedding_function=embeddings,
        collection_name="insurance_collection",
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )

    # 3. 初始化 RAG Pipeline
    pipeline = RagPipeline(vector_store)

    try:
        # 4. 查询所有产品
        async with AsyncSessionFactory() as session:
            service = ProductService(session)
            products = await list_all_products(service)

        print(f"共查询到 {len(products)} 个产品，开始构建 RAG 知识库")

        # 5. 逐产品执行入库
        for product in products:
            print(f"正在处理产品：{product.id} - {product.name}")
            await pipeline.ingest(product)

        print("RAG 知识库构建完成")
    finally:
        pipeline.close()
        await close_database()


if __name__ == "__main__":
    asyncio.run(main())
