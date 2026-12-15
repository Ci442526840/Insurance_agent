from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.product.models import Product
from decimal import Decimal


class ProductRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _build_conditions(category: str | None):
        # 1.status 必须是active
        conditions = [Product.status == 'active']
        # 2.如果 category 存在，则添加 category 的条件
        if category:
            conditions.append(Product.category == category)
        return conditions

    async def find_by_category(
            self, category: str | None, offset: int = 0, limit: int = 20
    ) -> list[Product]:
        result = await self.session.execute(
            select(Product)
            .where(*self._build_conditions(category))
            .order_by(Product.id.asc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def count_by_category(self, category: str | None):
        result = await self.session.execute(
            select(func.count())
            .select_from(Product)
            .where(*self._build_conditions(category))
        )
        return result.scalar_one()

    async def find_limited_by_category(
            self,
            category: str,
            premium_min: Decimal | None,
            limit: int,
    ) -> list[Product]:
        conditions = [
            Product.status == "active",
            Product.category == category,
        ]
        if premium_min is not None:
            conditions.append(Product.min_premium < premium_min)

        products = await self.session.scalars(
            select(Product)
            .where(*conditions)
            .order_by(
                Product.min_premium.asc().nullslast(),
                Product.id.asc(),
            )
            .limit(limit)
        )
        return products.all()
