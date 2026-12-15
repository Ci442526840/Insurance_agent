from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.product.schemas import ProductPage, ProductResponse
from app.modules.product.service import ProductService
from decimal import Decimal
from typing import Annotated

router = APIRouter(prefix="/api/v1/products", tags=["产品的接口"])


async def get_product_service(
        session: AsyncSession = Depends(get_session),
) -> ProductService:
    return ProductService(session)


@router.get("", response_model=ProductPage)
async def list_products(
        category: str | None = None,
        page: int = Query(1, ge=1, description="页码，从 1 开始"),
        page_size: int = Query(20, ge=1, le=100, description="每页条数"),
        service: ProductService = Depends(get_product_service),
) -> ProductPage:
    return await service.list_products(category, page, page_size)


@router.get("/candidates", response_model=list[ProductResponse])
async def list_candidates(
        categories: list[str] = Query(min_length=1),
        premium_min: Decimal | None = None,
        limit_per_category: int = 5,
        service: ProductService = Depends(get_product_service),
) -> list[ProductResponse]:
    return await service.list_candidates(
        categories=categories,
        premium_min=premium_min,
        limit_per_category=limit_per_category,
    )
