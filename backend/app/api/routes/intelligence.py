"""Phase 2 API endpoints for evidence processing, artifacts, entities, and timelines."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Entity,
    EntityMention,
    EvidenceItem,
    ExtractedArtifact,
    TimelineEvent,
)
from app.db.session import get_db
from app.schemas.extraction import (
    EntityDetailResponse,
    EntityMentionWithSourceResponse,
    EntitySummaryResponse,
    ExtractedArtifactResponse,
    ProcessingResultResponse,
    TimelineEventResponse,
)
from app.services import case_service, processing_service, vault_service

router = APIRouter(tags=["Evidence Intelligence"])


@router.post(
    "/evidence/{evidence_id}/process",
    response_model=ProcessingResultResponse,
    summary="Run parsing, NER, canonicalization, and timeline extraction on an evidence item",
)
def process_evidence(
    evidence_id: UUID,
    actor: str = Query(default="investigator"),
    db: Session = Depends(get_db),
):
    result = processing_service.process_evidence_item(db, evidence_id=evidence_id, actor=actor)
    return ProcessingResultResponse(**result)


@router.post(
    "/cases/{case_id}/process-all",
    response_model=List[ProcessingResultResponse],
    summary="Process all evidence items registered in a case",
)
def process_case_evidence(
    case_id: UUID,
    only_pending: bool = Query(default=False),
    actor: str = Query(default="investigator"),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    stmt = (
        select(EvidenceItem)
        .where(EvidenceItem.case_id == case_id)
        .order_by(EvidenceItem.uploaded_at.asc())
    )
    if only_pending:
        stmt = stmt.where(EvidenceItem.processing_status.in_(["UPLOADED", "PENDING", "FAILED"]))
    items = list(db.scalars(stmt).all())

    results: List[ProcessingResultResponse] = []
    for item in items:
        res = processing_service.process_evidence_item(db, evidence_id=item.id, actor=actor)
        results.append(ProcessingResultResponse(**res))
    return results


@router.get(
    "/evidence/{evidence_id}/artifacts",
    response_model=List[ExtractedArtifactResponse],
    summary="List extracted text blocks, PDF pages, CSV rows, JSON records, EXIF, and OCR blocks",
)
def list_evidence_artifacts(
    evidence_id: UUID,
    artifact_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    vault_service.get_evidence_or_404(db, evidence_id)
    stmt = (
        select(ExtractedArtifact)
        .where(ExtractedArtifact.evidence_id == evidence_id)
        .order_by(ExtractedArtifact.created_at.asc(), ExtractedArtifact.char_offset_start.asc())
    )
    if artifact_type:
        stmt = stmt.where(ExtractedArtifact.artifact_type == artifact_type)
    stmt = stmt.limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


def _build_entity_summary(db: Session, ent: Entity) -> EntitySummaryResponse:
    counts = db.execute(
        select(
            func.count(EntityMention.id),
            func.count(func.distinct(EntityMention.evidence_id)),
        ).where(EntityMention.entity_id == ent.id)
    ).one()
    return EntitySummaryResponse(
        id=ent.id,
        case_id=ent.case_id,
        entity_type=ent.entity_type,
        canonical_value=ent.canonical_value,
        display_label=ent.display_label,
        confidence_score=ent.confidence_score,
        matching_reasons=list(ent.matching_reasons or []),
        observed_variants=list(ent.observed_variants or []),
        attributes_json=dict(ent.attributes_json or {}),
        is_verified=ent.is_verified,
        mention_count=int(counts[0] or 0),
        evidence_count=int(counts[1] or 0),
        created_at=ent.created_at,
        updated_at=ent.updated_at,
    )


@router.get(
    "/cases/{case_id}/entities",
    response_model=List[EntitySummaryResponse],
    summary="List canonicalized entities discovered across case evidence",
)
def list_case_entities(
    case_id: UUID,
    entity_type: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None, min_length=1, max_length=128),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    stmt = (
        select(Entity)
        .where(Entity.case_id == case_id)
        .order_by(Entity.entity_type.asc(), Entity.display_label.asc())
    )
    if entity_type:
        stmt = stmt.where(Entity.entity_type == entity_type.upper())
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            Entity.display_label.ilike(pattern) | Entity.canonical_value.ilike(pattern)
        )
    stmt = stmt.limit(limit).offset(offset)
    entities = list(db.scalars(stmt).all())
    return [_build_entity_summary(db, ent) for ent in entities]


@router.get(
    "/entities/{entity_id}",
    response_model=EntityDetailResponse,
    summary="Retrieve canonical entity details and all source evidence mentions",
)
def get_entity_detail(entity_id: UUID, db: Session = Depends(get_db)):
    ent = db.get(Entity, entity_id)
    if ent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entity '{entity_id}' not found.",
        )

    summary = _build_entity_summary(db, ent)
    rows = db.execute(
        select(
            EntityMention,
            EvidenceItem.evidence_number,
            EvidenceItem.original_filename,
            ExtractedArtifact.artifact_type,
            ExtractedArtifact.page_or_row_ref,
        )
        .join(EvidenceItem, EntityMention.evidence_id == EvidenceItem.id)
        .join(ExtractedArtifact, EntityMention.artifact_id == ExtractedArtifact.id)
        .where(EntityMention.entity_id == ent.id)
        .order_by(EvidenceItem.uploaded_at.asc(), EntityMention.char_start.asc())
    ).all()

    mentions = [
        EntityMentionWithSourceResponse(
            id=m.id,
            entity_id=m.entity_id,
            evidence_id=m.evidence_id,
            evidence_number=ev_num,
            original_filename=orig_name,
            artifact_id=m.artifact_id,
            artifact_type=art_type,
            page_or_row_ref=ref,
            matched_text=m.matched_text,
            normalized_value=m.normalized_value,
            extractor_source=m.extractor_source,
            confidence_score=m.confidence_score,
            matching_reason=m.matching_reason,
            context_snippet=m.context_snippet,
            char_start=m.char_start,
            char_end=m.char_end,
            created_at=m.created_at,
        )
        for m, ev_num, orig_name, art_type, ref in rows
    ]

    return EntityDetailResponse(**summary.model_dump(), mentions=mentions)


@router.get(
    "/cases/{case_id}/timeline",
    response_model=List[TimelineEventResponse],
    summary="Retrieve chronological timeline events with source evidence provenance",
)
def get_case_timeline(
    case_id: UUID,
    evidence_id: Optional[UUID] = Query(default=None),
    include_ambiguous: bool = Query(default=True),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    stmt = (
        select(
            TimelineEvent,
            EvidenceItem.evidence_number,
            EvidenceItem.original_filename,
        )
        .join(EvidenceItem, TimelineEvent.evidence_id == EvidenceItem.id)
        .where(TimelineEvent.case_id == case_id)
    )
    if evidence_id is not None:
        stmt = stmt.where(TimelineEvent.evidence_id == evidence_id)
    if not include_ambiguous:
        stmt = stmt.where(TimelineEvent.is_ambiguous.is_(False))

    stmt = (
        stmt.order_by(
            TimelineEvent.event_timestamp.asc().nullslast(),
            TimelineEvent.created_at.asc(),
        )
        .limit(limit)
        .offset(offset)
    )

    rows = db.execute(stmt).all()
    return [
        TimelineEventResponse(
            id=ev.id,
            case_id=ev.case_id,
            evidence_id=ev.evidence_id,
            evidence_number=ev_num,
            original_filename=orig_name,
            artifact_id=ev.artifact_id,
            event_timestamp=ev.event_timestamp,
            timestamp_precision=ev.timestamp_precision,
            is_ambiguous=ev.is_ambiguous,
            has_explicit_time=ev.has_explicit_time,
            original_timezone=ev.original_timezone,
            raw_date_text=ev.raw_date_text,
            source_location=ev.source_location,
            event_type=ev.event_type,
            title=ev.title,
            description=ev.description,
            involved_entity_ids=list(ev.involved_entity_ids or []),
            created_at=ev.created_at,
        )
        for ev, ev_num, orig_name in rows
    ]
