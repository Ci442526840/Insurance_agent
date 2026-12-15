from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.infra.database import get_session
from app.modules.claim.schemas import ClaimDetailOut, ClaimGuideOut, ClaimPageOut
from app.modules.claim.service import ClaimService

router = APIRouter(prefix="/api/v1/claims", tags=["理赔接口"])
claim_guide_router = APIRouter(prefix="/api/v1/claim-guides", tags=["理赔指引接口"])


def get_service(session: AsyncSession = Depends(get_session)) -> ClaimService:
    return ClaimService(session)


@router.get("", response_model=ClaimPageOut)
async def list_claims(
    user_id: Annotated[int, Depends(get_current_user)],
    policy_id: UUID | None = None,
    claim_number: str | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    service: ClaimService = Depends(get_service),
) -> ClaimPageOut:
    return await service.list_by_user(
        user_id,
        policy_id=policy_id,
        claim_number=claim_number,
        page=page,
        page_size=page_size,
    )


@router.get("/by-number/{claim_number}", response_model=ClaimDetailOut)
async def get_claim_by_number(
    claim_number: str,
    user_id: Annotated[int, Depends(get_current_user)],
    service: ClaimService = Depends(get_service),
) -> ClaimDetailOut:
    return await service.get_owned_by_number(claim_number, user_id)


@router.get("/{claim_id}", response_model=ClaimDetailOut)
async def get_claim(
    claim_id: UUID,
    user_id: Annotated[int, Depends(get_current_user)],
    service: ClaimService = Depends(get_service),
) -> ClaimDetailOut:
    return await service.get_owned(claim_id, user_id)


@claim_guide_router.get("/{policy_id}", response_model=ClaimGuideOut)
async def get_claim_guide(
    policy_id: UUID,
    user_id: Annotated[int, Depends(get_current_user)],
    service: ClaimService = Depends(get_service),
) -> ClaimGuideOut:
    return await service.get_claim_guide(policy_id, user_id)
