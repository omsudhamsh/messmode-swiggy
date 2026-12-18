from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.deps import get_current_user
from app.models.core import User
from app.schemas import CollegeOut, CollegesOut
from app.services.colleges import search_colleges

router = APIRouter(prefix="/v1/colleges", tags=["colleges"])


@router.get("", response_model=CollegesOut)
async def list_colleges(
    q: str = Query(min_length=2, max_length=80),
    limit: int = Query(default=20, ge=1, le=50),
    _: User = Depends(get_current_user),
) -> CollegesOut:
    records = search_colleges(q, limit)
    return CollegesOut(
        items=[
            CollegeOut(
                id=college["id"],
                name=college["name"],
                district=college["district"],
                state=college["state"],
                institution_type=college["institution_type"],
            )
            for college in records
        ]
    )
