"""Immutable Evidence Vault service with streaming SHA-256 and integrity verification."""

import hashlib
import os
import shutil
import stat
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.security import (
    ALLOWED_EXTENSIONS,
    CANONICAL_MIME_BY_EXT,
    STREAM_CHUNK_SIZE,
    compute_file_sha256_streaming,
    sanitize_filename,
    validate_file_content,
)
from app.db.models import EvidenceItem, EvidenceProcessingRun
from app.schemas.evidence import IntegrityVerificationResponse
from app.services.audit_service import record_audit_event
from app.services.case_service import get_case_or_404


def _generate_evidence_number(db: Session, case_id: UUID) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"EV-{year}-"
    existing_count = db.scalar(
        select(func.count(EvidenceItem.id)).where(
            EvidenceItem.case_id == case_id,
            EvidenceItem.evidence_number.like(f"{prefix}%"),
        )
    ) or 0

    seq = existing_count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        exists = db.scalar(
            select(EvidenceItem.id).where(
                EvidenceItem.case_id == case_id,
                EvidenceItem.evidence_number == candidate,
            )
        )
        if exists is None:
            return candidate
        seq += 1


def _set_read_only(file_path: Path) -> None:
    """Protect vaulted evidence from accidental modification."""
    os.chmod(file_path, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)


async def ingest_evidence_upload(
    db: Session,
    *,
    case_id: UUID,
    upload_file: UploadFile,
    uploaded_by: str = "investigator",
    notes: Optional[str] = None,
) -> EvidenceItem:
    """Stream uploaded file, compute SHA-256, validate signature, and lock in vault."""
    start_ns = time.perf_counter_ns()
    settings = get_settings()
    case = get_case_or_404(db, case_id)

    clean_name = sanitize_filename(upload_file.filename or "evidence")
    extension = Path(clean_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        record_audit_event(
            db,
            action="EVIDENCE_UPLOAD_REJECTED",
            actor=uploaded_by,
            case_id=case.id,
            details={
                "original_filename": clean_name,
                "reason": f"Disallowed extension '{extension}'.",
            },
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported file extension '{extension}'. "
                f"Allowed: {sorted(ALLOWED_EXTENSIONS)}"
            ),
        )

    vault_root = settings.evidence_vault_path
    case_vault_dir = vault_root / str(case.id)
    staging_dir = vault_root / "_staging"
    case_vault_dir.mkdir(parents=True, exist_ok=True)
    staging_dir.mkdir(parents=True, exist_ok=True)

    tmp_path = staging_dir / f"{uuid4().hex}{extension}"
    hasher = hashlib.sha256()
    total_bytes = 0
    max_bytes = settings.max_upload_size_bytes

    try:
        with tmp_path.open("wb") as out_fh:
            while True:
                chunk = await upload_file.read(STREAM_CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
                    )
                hasher.update(chunk)
                out_fh.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded evidence file is empty (0 bytes).",
            )

        is_valid, validation_msg = validate_file_content(tmp_path, extension)
        if not is_valid:
            record_audit_event(
                db,
                action="EVIDENCE_UPLOAD_REJECTED",
                actor=uploaded_by,
                case_id=case.id,
                details={
                    "original_filename": clean_name,
                    "file_size_bytes": total_bytes,
                    "reason": validation_msg,
                },
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=validation_msg,
            )

        sha256_hex = hasher.hexdigest()
        evidence_number = _generate_evidence_number(db, case.id)
        final_filename = f"{evidence_number}_{sha256_hex[:12]}{extension}"
        final_path = case_vault_dir / final_filename

        shutil.move(str(tmp_path), str(final_path))
        _set_read_only(final_path)

        canonical_mime = CANONICAL_MIME_BY_EXT.get(
            extension, upload_file.content_type or "application/octet-stream"
        )
        now = datetime.now(timezone.utc)
        duration_ms = max(1, int((time.perf_counter_ns() - start_ns) / 1_000_000))

        evidence = EvidenceItem(
            case_id=case.id,
            evidence_number=evidence_number,
            original_filename=clean_name,
            stored_path=str(final_path),
            mime_type=canonical_mime,
            file_extension=extension,
            file_size_bytes=total_bytes,
            sha256_hash=sha256_hex,
            uploaded_by=uploaded_by.strip() or "investigator",
            notes=notes.strip() if notes else None,
            uploaded_at=now,
            processing_status="UPLOADED",
            last_verified_at=now,
            last_integrity_status="VERIFIED_AT_INGEST",
            metadata_json={
                "validation_note": validation_msg,
                "reported_content_type": upload_file.content_type,
                "read_only_locked": True,
            },
        )
        db.add(evidence)
        db.flush()

        run = EvidenceProcessingRun(
            evidence_id=evidence.id,
            stage="INGESTION_HASH",
            status="SUCCEEDED",
            records_extracted=0,
            duration_ms=duration_ms,
            details_json={
                "sha256_hash": sha256_hex,
                "file_size_bytes": total_bytes,
                "validation": validation_msg,
            },
            started_at=now,
            completed_at=now,
        )
        db.add(run)

        record_audit_event(
            db,
            action="EVIDENCE_UPLOADED",
            actor=evidence.uploaded_by,
            case_id=case.id,
            evidence_id=evidence.id,
            details={
                "evidence_number": evidence.evidence_number,
                "original_filename": evidence.original_filename,
                "sha256_hash": sha256_hex,
                "file_size_bytes": total_bytes,
                "mime_type": canonical_mime,
            },
        )

        db.commit()
        db.refresh(evidence)
        return evidence

    except HTTPException:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    except Exception as exc:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to ingest evidence: {exc}",
        ) from exc


def list_case_evidence(db: Session, case_id: UUID) -> List[EvidenceItem]:
    get_case_or_404(db, case_id)
    stmt = (
        select(EvidenceItem)
        .where(EvidenceItem.case_id == case_id)
        .order_by(EvidenceItem.uploaded_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_evidence_or_404(db: Session, evidence_id: UUID, *, load_runs: bool = False) -> EvidenceItem:
    stmt = select(EvidenceItem).where(EvidenceItem.id == evidence_id)
    if load_runs:
        stmt = stmt.options(selectinload(EvidenceItem.processing_runs))
    evidence = db.scalar(stmt)
    if evidence is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence '{evidence_id}' not found.",
        )
    return evidence


def verify_evidence_integrity(
    db: Session, *, evidence_id: UUID, actor: str = "investigator"
) -> IntegrityVerificationResponse:
    """Re-hash the vaulted file on disk and audit whether it matches ingested SHA-256."""
    start_ns = time.perf_counter_ns()
    evidence = get_evidence_or_404(db, evidence_id)
    vault_path = Path(evidence.stored_path)
    now = datetime.now(timezone.utc)

    if not vault_path.is_file():
        duration_ms = max(1, int((time.perf_counter_ns() - start_ns) / 1_000_000))
        evidence.last_verified_at = now
        evidence.last_integrity_status = "MISSING_FILE"

        db.add(
            EvidenceProcessingRun(
                evidence_id=evidence.id,
                stage="HASH_VERIFICATION",
                status="FAILED",
                records_extracted=0,
                duration_ms=duration_ms,
                error_message="Original vaulted file is missing from disk.",
                details_json={"expected_sha256": evidence.sha256_hash},
                started_at=now,
                completed_at=now,
            )
        )
        record_audit_event(
            db,
            action="HASH_MISMATCH",
            actor=actor,
            case_id=evidence.case_id,
            evidence_id=evidence.id,
            details={
                "evidence_number": evidence.evidence_number,
                "reason": "Vault file missing on disk.",
                "expected_sha256": evidence.sha256_hash,
            },
        )
        db.commit()
        return IntegrityVerificationResponse(
            evidence_id=evidence.id,
            evidence_number=evidence.evidence_number,
            file_exists=False,
            is_intact=False,
            expected_sha256=evidence.sha256_hash,
            computed_sha256=None,
            integrity_status="MISSING_FILE",
            verified_at=now,
        )

    computed_sha256 = compute_file_sha256_streaming(vault_path)
    is_intact = computed_sha256 == evidence.sha256_hash
    integrity_status = "VERIFIED" if is_intact else "TAMPERED_OR_MISMATCH"
    duration_ms = max(1, int((time.perf_counter_ns() - start_ns) / 1_000_000))

    evidence.last_verified_at = now
    evidence.last_integrity_status = integrity_status

    db.add(
        EvidenceProcessingRun(
            evidence_id=evidence.id,
            stage="HASH_VERIFICATION",
            status="SUCCEEDED" if is_intact else "FAILED",
            records_extracted=0,
            duration_ms=duration_ms,
            error_message=None if is_intact else "SHA-256 digest mismatch detected!",
            details_json={
                "expected_sha256": evidence.sha256_hash,
                "computed_sha256": computed_sha256,
                "is_intact": is_intact,
            },
            started_at=now,
            completed_at=now,
        )
    )

    record_audit_event(
        db,
        action="HASH_VERIFIED" if is_intact else "HASH_MISMATCH",
        actor=actor,
        case_id=evidence.case_id,
        evidence_id=evidence.id,
        details={
            "evidence_number": evidence.evidence_number,
            "expected_sha256": evidence.sha256_hash,
            "computed_sha256": computed_sha256,
            "is_intact": is_intact,
        },
    )
    db.commit()

    return IntegrityVerificationResponse(
        evidence_id=evidence.id,
        evidence_number=evidence.evidence_number,
        file_exists=True,
        is_intact=is_intact,
        expected_sha256=evidence.sha256_hash,
        computed_sha256=computed_sha256,
        integrity_status=integrity_status,
        verified_at=now,
    )
