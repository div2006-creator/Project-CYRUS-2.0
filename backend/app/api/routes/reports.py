"""Forensic PDF report generation and download endpoints."""

from pathlib import Path
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import InvestigationReport
from app.db.session import get_db
from app.schemas.phase3 import InvestigationReportResponse, ReportCreateRequest
from app.services import audit_service, case_service
from app.services.report_service import generate_forensic_pdf_report

router = APIRouter(tags=["Forensic Reports"])


@router.post(
    "/cases/{case_id}/reports",
    response_model=InvestigationReportResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a structured forensic PDF report for a case",
)
def create_forensic_report(
    case_id: UUID,
    payload: Optional[ReportCreateRequest] = Body(default=None),
    db: Session = Depends(get_db),
):
    req = payload or ReportCreateRequest()
    return generate_forensic_pdf_report(
        db,
        case_id=case_id,
        title=req.title,
        is_synthetic_demo=req.is_synthetic_demo,
        generated_by=req.generated_by,
    )


@router.get(
    "/cases/{case_id}/reports",
    response_model=List[InvestigationReportResponse],
    summary="List generated forensic PDF reports for a case",
)
def list_case_reports(case_id: UUID, db: Session = Depends(get_db)):
    case_service.get_case_or_404(db, case_id)
    stmt = (
        select(InvestigationReport)
        .where(InvestigationReport.case_id == case_id)
        .order_by(InvestigationReport.generated_at.desc())
    )
    return list(db.scalars(stmt).all())


@router.get(
    "/reports/{report_id}/download",
    summary="Download a generated forensic PDF report",
)
def download_report_pdf(
    report_id: UUID,
    actor: str = Query(default="investigator"),
    db: Session = Depends(get_db),
):
    report = db.get(InvestigationReport, report_id)
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report '{report_id}' not found.",
        )

    pdf_file = Path(report.pdf_path)
    if not pdf_file.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generated PDF file is missing on disk.",
        )

    audit_service.record_audit_event(
        db,
        action="REPORT_DOWNLOADED",
        actor=actor,
        case_id=report.case_id,
        details={
            "report_number": report.report_number,
            "report_id": str(report.id),
            "pdf_sha256": report.pdf_sha256,
        },
    )
    db.commit()

    return FileResponse(
        path=str(pdf_file),
        media_type="application/pdf",
        filename=f"{report.report_number}.pdf",
    )
