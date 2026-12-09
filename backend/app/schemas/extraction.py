"""Pydantic v2 schemas for Phase 2 extraction, canonical entities, mentions, and timeline."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ProcessingResultResponse(BaseModel):
    """Outcome summary from running the Phase 2 intelligence pipeline on an evidence item."""

    evidence_id: UUID
    evidence_number: str
    processing_status: str
    artifacts_count: int
    entities_mentions_count: int
    timeline_events_count: int
    warnings: List[str] = []
    error_message: Optional[str] = None


class ExtractedArtifactResponse(BaseModel):
    """Single extracted text block, PDF page, CSV row, JSON record, EXIF, or OCR block."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    evidence_id: UUID
    artifact_type: str
    page_or_row_ref: str
    raw_text: str
    structured_data: Optional[Dict[str, Any]]
    char_offset_start: Optional[int]
    char_offset_end: Optional[int]
    created_at: datetime


class EntitySummaryResponse(BaseModel):
    """Canonicalized forensic entity aggregated across a case."""

    id: UUID
    case_id: UUID
    entity_type: str
    canonical_value: str
    display_label: str
    confidence_score: float
    matching_reasons: List[str]
    observed_variants: List[str]
    attributes_json: Dict[str, Any]
    is_verified: bool
    mention_count: int
    evidence_count: int
    created_at: datetime
    updated_at: datetime


class EntityMentionWithSourceResponse(BaseModel):
    """Single entity mention with exact source evidence & artifact provenance."""

    id: UUID
    entity_id: UUID
    evidence_id: UUID
    evidence_number: str
    original_filename: str
    artifact_id: UUID
    artifact_type: str
    page_or_row_ref: str
    matched_text: str
    normalized_value: str
    extractor_source: str
    confidence_score: float
    matching_reason: str
    context_snippet: str
    char_start: Optional[int]
    char_end: Optional[int]
    created_at: datetime


class EntityDetailResponse(EntitySummaryResponse):
    """Canonical entity with full provenance list of source mentions."""

    mentions: List[EntityMentionWithSourceResponse] = []


class TimelineEventResponse(BaseModel):
    """Chronological timeline event linked to source evidence and location."""

    id: UUID
    case_id: UUID
    evidence_id: UUID
    evidence_number: str
    original_filename: str
    artifact_id: Optional[UUID]
    event_timestamp: Optional[datetime]
    timestamp_precision: str
    is_ambiguous: bool
    has_explicit_time: bool
    original_timezone: Optional[str]
    raw_date_text: str
    source_location: str
    event_type: str
    title: str
    description: str
    involved_entity_ids: List[str]
    created_at: datetime
