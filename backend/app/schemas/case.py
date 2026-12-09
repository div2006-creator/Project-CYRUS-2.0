"""Pydantic v2 schemas for Case management endpoints."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CaseCreate(BaseModel):
    """Request payload for creating an investigation case."""

    title: str = Field(..., min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, max_length=4000)
    lead_investigator: str = Field(..., min_length=2, max_length=128)
    case_number: Optional[str] = Field(
        default=None,
        min_length=3,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Optional custom case identifier (auto-generated if omitted).",
    )


class CaseSummaryResponse(BaseModel):
    """Case summary with real database evidence counts."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_number: str
    title: str
    description: Optional[str]
    lead_investigator: str
    status: str
    evidence_count: int = 0
    verified_evidence_count: int = 0
    created_at: datetime
    updated_at: datetime


class CaseDetailResponse(CaseSummaryResponse):
    """Detailed case view including total vaulted bytes."""

    total_evidence_bytes: int = 0
