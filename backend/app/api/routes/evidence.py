"""Evidence upload, vault retrieval, processing history, and SHA-256 verification endpoints."""

from pathlib import Path
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.evidence import (
    EvidenceDetailResponse,
    EvidenceItemResponse,
    EvidenceProcessingRunResponse,
    IntegrityVerificationResponse,
)
from app.services import audit_service, vault_service

router = APIRouter(tags=["Evidence Vault"])


@router.post(
    "/cases/{case_id}/evidence",
    response_model=EvidenceItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload digital evidence, compute streaming SHA-256, and lock in immutable vault",
)
async def upload_evidence(
    case_id: UUID,
    file: UploadFile = File(...),
    uploaded_by: str = Form(default="investigator"),
    notes: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
):
    return await vault_service.ingest_evidence_upload(
        db,
        case_id=case_id,
        upload_file=file,
        uploaded_by=uploaded_by,
        notes=notes,
    )


@router.get(
    "/cases/{case_id}/evidence",
    response_model=List[EvidenceItemResponse],
    summary="List all evidence items registered under a case",
)
def list_case_evidence(case_id: UUID, db: Session = Depends(get_db)):
    return vault_service.list_case_evidence(db, case_id)


@router.get(
    "/evidence/{evidence_id}",
    response_model=EvidenceDetailResponse,
    summary="Retrieve evidence metadata and processing history",
)
def get_evidence_detail(evidence_id: UUID, db: Session = Depends(get_db)):
    return vault_service.get_evidence_or_404(db, evidence_id, load_runs=True)


@router.get(
    "/evidence/{evidence_id}/history",
    response_model=List[EvidenceProcessingRunResponse],
    summary="Retrieve evidence processing and verification history",
)
def get_evidence_history(evidence_id: UUID, db: Session = Depends(get_db)):
    evidence = vault_service.get_evidence_or_404(db, evidence_id, load_runs=True)
    return evidence.processing_runs


@router.post(
    "/evidence/{evidence_id}/verify-integrity",
    response_model=IntegrityVerificationResponse,
    summary="Re-compute SHA-256 of vaulted evidence file and verify immutability",
)
def verify_evidence_integrity(
    evidence_id: UUID,
    actor: str = Query(default="investigator"),
    db: Session = Depends(get_db),
):
    return vault_service.verify_evidence_integrity(db, evidence_id=evidence_id, actor=actor)


@router.get(
    "/evidence/{evidence_id}/download",
    summary="Download the original preserved evidence file without modification",
)
def download_original_evidence(
    evidence_id: UUID,
    actor: str = Query(default="investigator"),
    db: Session = Depends(get_db),
):
    evidence = vault_service.get_evidence_or_404(db, evidence_id)
    vault_path = Path(evidence.stored_path)
    if not vault_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original vaulted file is missing from storage.",
        )

    audit_service.record_audit_event(
        db,
        action="EVIDENCE_DOWNLOADED",
        actor=actor,
        case_id=evidence.case_id,
        evidence_id=evidence.id,
        details={
            "evidence_number": evidence.evidence_number,
            "original_filename": evidence.original_filename,
            "sha256_hash": evidence.sha256_hash,
        },
    )
    db.commit()

    return FileResponse(
        path=str(vault_path),
        media_type=evidence.mime_type,
        filename=evidence.original_filename,
    )
