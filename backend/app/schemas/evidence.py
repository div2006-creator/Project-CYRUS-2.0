"""Pydantic v2 schemas for Evidence Vault, Integrity Verification, and History."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class EvidenceProcessingRunResponse(BaseModel):
    """Single stage execution record for an evidence item."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    evidence_id: UUID
    stage: str
    status: str
    records_extracted: int
    duration_ms: int
    details_json: Dict[str, Any]
    error_message: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]


class EvidenceItemResponse(BaseModel):
    """Registered immutable evidence record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    evidence_number: str
    original_filename: str
    stored_path: str
    mime_type: str
    file_extension: str
    file_size_bytes: int
    sha256_hash: str
    uploaded_by: str
    notes: Optional[str]
    uploaded_at: datetime
    processing_status: str
    last_verified_at: Optional[datetime]
    last_integrity_status: str
    metadata_json: Dict[str, Any]


class EvidenceDetailResponse(EvidenceItemResponse):
    """Evidence record including full processing history."""

    processing_runs: List[EvidenceProcessingRunResponse] = []


class IntegrityVerificationResponse(BaseModel):
    """Result of streaming SHA-256 verification against vaulted original file."""

    evidence_id: UUID
    evidence_number: str
    file_exists: bool
    is_intact: bool
    expected_sha256: str
    computed_sha256: Optional[str]
    integrity_status: str
    verified_at: datetime
