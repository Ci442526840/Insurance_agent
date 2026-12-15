from app.modules.product.models import Product
from mineru import MinerU
from app.core.config import settings, APP_ROOT
from langchain.chat_models import init_chat_model
from uuid import uuid4
from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from app.rag.models import ParentChunk
from langchain_milvus import Milvus, BM25BuiltInFunction
from app.rag.embeddings import create_embeddings
from app.rag.repository import ParentChunkRepository
from app.infra.database import AsyncSessionFactory


class RagPipeline:
    def __init__(self, vector_store: Milvus):
        # 创建mineru用来解析文档
        self._minerU = MinerU(settings.rag.mineru_token)
        # 创建llm用来优化文档
        self._llm = init_chat_model(
            model=settings.llm.model_name,
            model_provider=settings.llm.model_provider,
            base_url=settings.llm.base_url,
            api_key=settings.llm.api_key,
            extra_body=settings.llm.extra_body,
            max_tokens=10000
        )
        # 创建TextSpliter切分器分别存向量库和数据库
        #   markdown切分器，切父块
        self._markdown_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "h1"),
                ("##", "h2"),
                ("###", "h3"),
                ("####", "h4"),
            ],
            strip_headers=True,
        )
        #   递归切分器，切子块
        self._child_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50,
            separators=["\n\n", "\n", "。", "；", ";", "，", ","],
            keep_separator="end",
        )
        # 向量嵌入器，存向量库
        self._embeddings = create_embeddings()
        # 初始化 VectorStore，会自动创建Collection
        self._vector_store = vector_store

    async def ingest(self, product: Product):
        # 1.加载和解析文档，并通过提示词+ai优化文档结构
        file_path = f"{APP_ROOT}/data/raw/kb/{product.clause_name}"
        markdown = self._parse_markdown(file_path)
        # 2.切分文档并处理父子块
        parent_chunks, child_chunks = self._split_docs(markdown, product)
        # 3.存向量库milvus
        await self._save_child_chunks(child_chunks, product)
        # 4.存数据库postgres
        await self._save_parent_chunks(parent_chunks, product)

    # 解析并优化文档
    def _parse_markdown(self, file_path):
        result = self._minerU.extract(file_path)
        MARKDOWN_OPTIMIZATION_PROMPT = """
                       下面这份Markdown文档是从保险条款PDF解析得来，由于PDF中的各个小节是以表格形式存在，所以解析时出现错乱。你分析内容，帮我转为格式正确的Markdown，特别是标题编号要正确。
                       - 标题等级要从1级标题开始，逐层增加，目录和文档名不计入标题等级。
                       - 输出结果中不要包含正文开始之前的部分。
                       - 输出结果只包含Markdown正文，不要解释或代码围栏。
                       - 不要修改保险条款。
                       """.strip()
        response = self._llm.invoke([
            {"role": "system", "content": MARKDOWN_OPTIMIZATION_PROMPT},
            {"role": "user", "content": result.markdown},
        ])
        return response.content

    # 切分父子知识块
    def _split_docs(self, markdown, product):
        # 先用markdown切分，得到父块小节信息
        sections = self._markdown_splitter.split_text(markdown)
        # 处理父子块
        parent_chunks: list[ParentChunk] = []
        child_chunks: list[Document] = []

        # 遍历父块小节
        for section in sections:
            # 生成章节路径，section.metadata就是每一级标题的字典，values刚好得到标题列表
            section_path = list(section.metadata.values())
            # 组织 parent_chunk
            parent = ParentChunk(
                id=uuid4(),
                product_id=product.id,
                content=section.page_content,
                section_path=section_path,
                clause_name=product.clause_name
            )
            parent_chunks.append(parent)

            # 重新组织section的metadata，会作为所有子块的metadata
            section.metadata = {
                "product_id": product.id,
                "parent_id": str(parent.id)
            }
            # 切分section，生成child的Document列表，并且沿用section的metadata
            children = self._child_splitter.split_documents([section])
            # 把父的section_path拼接到子content中，使信息完整
            section_path_header = "\n".join(section_path) + "\n"
            for c in children:
                c.page_content = section_path_header + c.page_content
            child_chunks.extend(children)
        return parent_chunks, child_chunks

    # 存向量库milvus
    async def _save_child_chunks(self, child_chunks: list[Document], product: Product):
        # 删除旧文档
        self._vector_store.delete(expr=f"product_id=={product.id}")
        # 添加新文档
        self._vector_store.add_documents(child_chunks)

    # 存数据库postgres
    async def _save_parent_chunks(self, parent_chunks: list[ParentChunk], product: Product):
        async with AsyncSessionFactory() as session:
            async with session.begin():
                parent_chunk_repo = ParentChunkRepository(session)
                await parent_chunk_repo.delete_by_product_id(product.id)
                parent_chunk_repo.add_all(parent_chunks)

    def close(self):
        """关闭mineru连接"""
        self._minerU.close()