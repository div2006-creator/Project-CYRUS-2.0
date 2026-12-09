"""Persistent chain-of-custody audit log API endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.audit import AuditLogResponse
from app.services import audit_service, case_service

router = APIRouter(tags=["Audit Trail"])


@router.get(
    "/audit-logs",
    response_model=List[AuditLogResponse],
    summary="List persistent system and chain-of-custody audit logs",
)
def list_audit_logs(
    case_id: Optional[UUID] = Query(default=None),
    evidence_id: Optional[UUID] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return audit_service.list_audit_logs(
        db,
        case_id=case_id,
        evidence_id=evidence_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/cases/{case_id}/audit-logs",
    response_model=List[AuditLogResponse],
    summary="List chain-of-custody audit logs for a specific case",
)
def list_case_audit_logs(
    case_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    return audit_service.list_audit_logs(db, case_id=case_id, limit=limit, offset=offset)
