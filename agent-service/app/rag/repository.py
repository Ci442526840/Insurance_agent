from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.models import ParentChunk


class ParentChunkRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    # 删除指定 product_id 的所有 ParentChunk
    async def delete_by_product_id(self, product_id: int) -> None:
        await self.session.execute(
            delete(ParentChunk).where(
                ParentChunk.product_id == product_id
            )
        )

    # 添加多个 ParentChunk
    def add_all(self, parent_chunks: list[ParentChunk]) -> None:
        self.session.add_all(parent_chunks)

    # 根据id查询多个parent_chunks
    async def query_by_ids(self, ids: list[str]) -> list[ParentChunk]:
        result = await self.session.scalars(
            select(ParentChunk).where(ParentChunk.id.in_(ids))
        )
        return result.all()
