"""Case management business logic and live aggregate queries."""

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Case, EvidenceItem
from app.schemas.case import CaseCreate, CaseDetailResponse, CaseSummaryResponse
from app.services.audit_service import record_audit_event


def _generate_case_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"SBIC-{year}-"
    existing_count = db.scalar(
        select(func.count(Case.id)).where(Case.case_number.like(f"{prefix}%"))
    ) or 0

    seq = existing_count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        exists = db.scalar(select(Case.id).where(Case.case_number == candidate))
        if exists is None:
            return candidate
        seq += 1


def create_case(db: Session, payload: CaseCreate) -> CaseSummaryResponse:
    """Create a new investigation case and log CASE_CREATED in audit_logs."""
    case_number = payload.case_number or _generate_case_number(db)
    existing = db.scalar(select(Case).where(Case.case_number == case_number))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Case number '{case_number}' already exists.",
        )

    case = Case(
        case_number=case_number,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        lead_investigator=payload.lead_investigator.strip(),
        status="OPEN",
    )
    db.add(case)
    db.flush()

    record_audit_event(
        db,
        action="CASE_CREATED",
        actor=case.lead_investigator,
        case_id=case.id,
        details={
            "case_number": case.case_number,
            "title": case.title,
        },
    )
    db.commit()
    db.refresh(case)

    return CaseSummaryResponse(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        lead_investigator=case.lead_investigator,
        status=case.status,
        evidence_count=0,
        verified_evidence_count=0,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


def list_cases(db: Session, limit: int = 50, offset: int = 0) -> List[CaseSummaryResponse]:
    """List cases with live evidence counts from PostgreSQL."""
    cases = list(
        db.scalars(select(Case).order_by(Case.created_at.desc()).limit(limit).offset(offset)).all()
    )
    results: List[CaseSummaryResponse] = []
    for case in cases:
        counts = db.execute(
            select(
                func.count(EvidenceItem.id),
                func.count(EvidenceItem.id).filter(
                    EvidenceItem.last_integrity_status.in_(["VERIFIED_AT_INGEST", "VERIFIED"])
                ),
            ).where(EvidenceItem.case_id == case.id)
        ).one()

        results.append(
            CaseSummaryResponse(
                id=case.id,
                case_number=case.case_number,
                title=case.title,
                description=case.description,
                lead_investigator=case.lead_investigator,
                status=case.status,
                evidence_count=int(counts[0] or 0),
                verified_evidence_count=int(counts[1] or 0),
                created_at=case.created_at,
                updated_at=case.updated_at,
            )
        )
    return results


def get_case_or_404(db: Session, case_id: UUID) -> Case:
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case '{case_id}' not found.",
        )
    return case


def get_case_detail(db: Session, case_id: UUID) -> CaseDetailResponse:
    """Return case metadata and live storage/integrity aggregates."""
    case = get_case_or_404(db, case_id)
    stats = db.execute(
        select(
            func.count(EvidenceItem.id),
            func.count(EvidenceItem.id).filter(
                EvidenceItem.last_integrity_status.in_(["VERIFIED_AT_INGEST", "VERIFIED"])
            ),
            func.coalesce(func.sum(EvidenceItem.file_size_bytes), 0),
        ).where(EvidenceItem.case_id == case.id)
    ).one()

    return CaseDetailResponse(
        id=case.id,
        case_number=case.case_number,
        title=case.title,
        description=case.description,
        lead_investigator=case.lead_investigator,
        status=case.status,
        evidence_count=int(stats[0] or 0),
        verified_evidence_count=int(stats[1] or 0),
        total_evidence_bytes=int(stats[2] or 0),
        created_at=case.created_at,
        updated_at=case.updated_at,
    )
