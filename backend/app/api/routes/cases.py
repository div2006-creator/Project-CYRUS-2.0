"""Case management API endpoints."""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.case import CaseCreate, CaseDetailResponse, CaseSummaryResponse
from app.services import case_service

router = APIRouter(prefix="/cases", tags=["Cases"])


@router.post(
    "",
    response_model=CaseSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new digital forensics investigation case",
)
def create_case(payload: CaseCreate, db: Session = Depends(get_db)) -> CaseSummaryResponse:
    return case_service.create_case(db, payload)


@router.get(
    "",
    response_model=List[CaseSummaryResponse],
    summary="List investigation cases with live evidence counts",
)
def list_cases(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[CaseSummaryResponse]:
    return case_service.list_cases(db, limit=limit, offset=offset)


@router.get(
    "/{case_id}",
    response_model=CaseDetailResponse,
    summary="Retrieve a single case with storage and integrity summary",
)
def get_case(case_id: UUID, db: Session = Depends(get_db)) -> CaseDetailResponse:
    return case_service.get_case_detail(db, case_id)
