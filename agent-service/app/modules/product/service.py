from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.product.repository import ProductRepository
from app.modules.product.schemas import ProductPage, ProductResponse
from decimal import Decimal
from app.modules.product.models import Product


class ProductService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = ProductRepository(session)

    async def list_products(
            self,
            category: str | None = None,
            page: int = 1,
            page_size: int = 20,
    ) -> ProductPage:
        offset = (page - 1) * page_size
        products = await self.repository.find_by_category(category, offset, page_size)
        total = await self.repository.count_by_category(category)
        return ProductPage(
            items=products,
            total=total,
            page=page,
            page_size=page_size,
        )

    async def list_candidates(
            self,
            categories: list[str],
            premium_min: Decimal | None,
            limit_per_category: int,
    ) -> list[Product]:
        candidate_products: list[Product] = []

        for category in dict.fromkeys(categories):
            products = await self.repository.find_limited_by_category(
                category=category,
                premium_min=premium_min,
                limit=limit_per_category,
            )
            candidate_products.extend(products)

        return candidate_products
