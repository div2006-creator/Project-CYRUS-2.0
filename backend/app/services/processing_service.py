"""End-to-end Phase 2 evidence intelligence orchestrator."""

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import (
    Entity,
    EntityMention,
    EvidenceItem,
    EvidenceProcessingRun,
    ExtractedArtifact,
    TimelineEvent,
)
from app.services.audit_service import record_audit_event
from app.services.nlp.canonicalizer import canonicalize_entity
from app.services.nlp.entity_extractor import extract_entities_from_chunk
from app.services.nlp.timeline_builder import extract_timeline_from_chunk
from app.services.parsers import EvidenceParseError
from app.services.parsers.dispatcher import parse_evidence_file
from app.services.vault_service import get_evidence_or_404


def _cleanup_prior_extractions(db: Session, evidence: EvidenceItem) -> None:
    """Remove prior derived artifacts/mentions/events for idempotent re-processing."""
    affected_entity_ids = list(
        db.scalars(
            select(EntityMention.entity_id)
            .where(EntityMention.evidence_id == evidence.id)
            .distinct()
        ).all()
    )

    db.execute(delete(TimelineEvent).where(TimelineEvent.evidence_id == evidence.id))
    db.execute(delete(EntityMention).where(EntityMention.evidence_id == evidence.id))
    db.execute(delete(ExtractedArtifact).where(ExtractedArtifact.evidence_id == evidence.id))
    db.flush()

    # Prune orphaned entities or refresh variants on surviving entities
    for ent_id in affected_entity_ids:
        remaining = list(
            db.scalars(select(EntityMention).where(EntityMention.entity_id == ent_id)).all()
        )
        if not remaining:
            ent = db.get(Entity, ent_id)
            if ent is not None:
                db.delete(ent)
        else:
            ent = db.get(Entity, ent_id)
            if ent is not None:
                variants: List[str] = []
                reasons: List[str] = []
                for m in remaining:
                    if m.matched_text not in variants:
                        variants.append(m.matched_text)
                    if m.matching_reason not in reasons:
                        reasons.append(m.matching_reason)
                distinct_ev = {m.evidence_id for m in remaining}
                if len(distinct_ev) > 1:
                    reasons.append("CORROBORATED_ACROSS_MULTIPLE_EVIDENCE")
                ent.observed_variants = variants
                ent.matching_reasons = reasons
    db.flush()


def process_evidence_item(
    db: Session,
    *,
    evidence_id: UUID,
    actor: str = "investigator",
) -> Dict[str, object]:
    """
    Parse an immutable vaulted evidence item, extract entities & canonicalize them,
    and build source-linked timeline events.
    """
    total_start = time.perf_counter_ns()
    evidence = get_evidence_or_404(db, evidence_id)
    vault_path = Path(evidence.stored_path)

    evidence.processing_status = "PROCESSING"
    db.flush()

    _cleanup_prior_extractions(db, evidence)

    # 1. Parsing Stage
    parse_start = time.perf_counter_ns()
    try:
        outcome = parse_evidence_file(vault_path, evidence.file_extension)
    except EvidenceParseError as exc:
        now = datetime.now(timezone.utc)
        dur_ms = max(1, int((time.perf_counter_ns() - parse_start) / 1_000_000))
        evidence.processing_status = "FAILED"
        db.add(
            EvidenceProcessingRun(
                evidence_id=evidence.id,
                stage="TEXT_EXTRACTION",
                status="FAILED",
                records_extracted=0,
                duration_ms=dur_ms,
                error_message=str(exc),
                details_json={"extension": evidence.file_extension},
                started_at=now,
                completed_at=now,
            )
        )
        record_audit_event(
            db,
            action="EXTRACTION_FAILED",
            actor=actor,
            case_id=evidence.case_id,
            evidence_id=evidence.id,
            details={"evidence_number": evidence.evidence_number, "error": str(exc)},
        )
        db.commit()
        return {
            "evidence_id": evidence.id,
            "evidence_number": evidence.evidence_number,
            "processing_status": "FAILED",
            "artifacts_count": 0,
            "entities_mentions_count": 0,
            "timeline_events_count": 0,
            "warnings": [],
            "error_message": str(exc),
        }

    parse_ms = max(1, int((time.perf_counter_ns() - parse_start) / 1_000_000))
    now = datetime.now(timezone.utc)

    # Persist extracted artifacts
    artifact_rows: List[Tuple[ExtractedArtifact, object]] = []
    for chunk in outcome.chunks:
        art = ExtractedArtifact(
            evidence_id=evidence.id,
            artifact_type=chunk.artifact_type,
            page_or_row_ref=chunk.page_or_row_ref,
            raw_text=chunk.raw_text,
            structured_data=chunk.structured_data,
            char_offset_start=chunk.char_offset_start,
            char_offset_end=chunk.char_offset_end,
        )
        db.add(art)
        artifact_rows.append((art, chunk))

    db.flush()

    # Merge parser metadata into evidence.metadata_json without mutating vault file
    merged_meta = dict(evidence.metadata_json or {})
    merged_meta["parser_metadata"] = outcome.metadata
    if outcome.warnings:
        merged_meta["parser_warnings"] = outcome.warnings
    evidence.metadata_json = merged_meta

    db.add(
        EvidenceProcessingRun(
            evidence_id=evidence.id,
            stage="TEXT_EXTRACTION",
            status="SUCCEEDED",
            records_extracted=len(artifact_rows),
            duration_ms=parse_ms,
            details_json={"warnings": outcome.warnings, "metadata": outcome.metadata},
            started_at=now,
            completed_at=now,
        )
    )

    # 2. Entity Extraction & Canonicalization Stage
    nlp_start = time.perf_counter_ns()
    mention_count = 0
    artifact_entity_ids: Dict[UUID, List[str]] = {}

    for art, chunk in artifact_rows:
        candidates = extract_entities_from_chunk(chunk)
        ent_ids_for_art: List[str] = []

        for cand in candidates:
            canon = canonicalize_entity(cand.entity_type, cand.matched_text)
            entity = db.scalar(
                select(Entity).where(
                    Entity.case_id == evidence.case_id,
                    Entity.entity_type == cand.entity_type,
                    Entity.canonical_value == canon.canonical_value,
                )
            )

            if entity is None:
                entity = Entity(
                    case_id=evidence.case_id,
                    entity_type=cand.entity_type,
                    canonical_value=canon.canonical_value,
                    display_label=canon.display_label,
                    confidence_score=cand.confidence_score,
                    matching_reasons=[canon.matching_reason],
                    observed_variants=[cand.matched_text],
                    attributes_json={"extractors": [cand.extractor_source]},
                )
                db.add(entity)
                db.flush()
            else:
                variants = list(entity.observed_variants or [])
                if cand.matched_text not in variants:
                    variants.append(cand.matched_text)
                entity.observed_variants = variants

                reasons = list(entity.matching_reasons or [])
                if canon.matching_reason not in reasons:
                    reasons.append(canon.matching_reason)

                # Check if corroborated across distinct evidence items
                existing_ev_ids = set(
                    db.scalars(
                        select(EntityMention.evidence_id).where(EntityMention.entity_id == entity.id)
                    ).all()
                )
                existing_ev_ids.add(evidence.id)
                if len(existing_ev_ids) > 1 and "CORROBORATED_ACROSS_MULTIPLE_EVIDENCE" not in reasons:
                    reasons.append("CORROBORATED_ACROSS_MULTIPLE_EVIDENCE")
                entity.matching_reasons = reasons

                base_conf = max(entity.confidence_score, cand.confidence_score)
                boost = 0.03 * max(0, len(existing_ev_ids) - 1)
                entity.confidence_score = round(min(0.99, base_conf + boost), 3)

                attrs = dict(entity.attributes_json or {})
                extractors = list(attrs.get("extractors", []))
                if cand.extractor_source not in extractors:
                    extractors.append(cand.extractor_source)
                attrs["extractors"] = extractors
                entity.attributes_json = attrs

            mention = EntityMention(
                entity_id=entity.id,
                evidence_id=evidence.id,
                artifact_id=art.id,
                matched_text=cand.matched_text[:255],
                normalized_value=canon.canonical_value[:255],
                extractor_source=cand.extractor_source,
                confidence_score=cand.confidence_score,
                matching_reason=canon.matching_reason,
                context_snippet=cand.context_snippet,
                char_start=cand.char_start,
                char_end=cand.char_end,
            )
            db.add(mention)
            mention_count += 1
            if str(entity.id) not in ent_ids_for_art:
                ent_ids_for_art.append(str(entity.id))

        artifact_entity_ids[art.id] = ent_ids_for_art

    nlp_ms = max(1, int((time.perf_counter_ns() - nlp_start) / 1_000_000))
    nlp_done = datetime.now(timezone.utc)
    db.add(
        EvidenceProcessingRun(
            evidence_id=evidence.id,
            stage="ENTITY_EXTRACTION_AND_CANONICALIZATION",
            status="SUCCEEDED",
            records_extracted=mention_count,
            duration_ms=nlp_ms,
            details_json={"mentions_created": mention_count},
            started_at=now,
            completed_at=nlp_done,
        )
    )

    # 3. Timeline Reconstruction Stage
    tl_start = time.perf_counter_ns()
    tl_count = 0
    for art, chunk in artifact_rows:
        tl_candidates = extract_timeline_from_chunk(chunk)
        involved_ids = artifact_entity_ids.get(art.id, [])
        for ev in tl_candidates:
            db.add(
                TimelineEvent(
                    case_id=evidence.case_id,
                    evidence_id=evidence.id,
                    artifact_id=art.id,
                    event_timestamp=ev.event_timestamp,
                    timestamp_precision=ev.timestamp_precision,
                    is_ambiguous=ev.is_ambiguous,
                    has_explicit_time=ev.has_explicit_time,
                    original_timezone=ev.original_timezone,
                    raw_date_text=ev.raw_date_text[:128],
                    source_location=ev.source_location[:128],
                    event_type=ev.event_type,
                    title=ev.title[:255],
                    description=ev.description,
                    involved_entity_ids=involved_ids,
                )
            )
            tl_count += 1

    tl_ms = max(1, int((time.perf_counter_ns() - tl_start) / 1_000_000))
    tl_done = datetime.now(timezone.utc)
    db.add(
        EvidenceProcessingRun(
            evidence_id=evidence.id,
            stage="TIMELINE_BUILD",
            status="SUCCEEDED",
            records_extracted=tl_count,
            duration_ms=tl_ms,
            details_json={"timeline_events_created": tl_count},
            started_at=nlp_done,
            completed_at=tl_done,
        )
    )

    evidence.processing_status = "COMPLETED"
    total_ms = max(1, int((time.perf_counter_ns() - total_start) / 1_000_000))

    record_audit_event(
        db,
        action="EVIDENCE_PROCESSED",
        actor=actor,
        case_id=evidence.case_id,
        evidence_id=evidence.id,
        details={
            "evidence_number": evidence.evidence_number,
            "artifacts_count": len(artifact_rows),
            "entities_mentions_count": mention_count,
            "timeline_events_count": tl_count,
            "warnings": outcome.warnings,
            "duration_ms": total_ms,
        },
    )

    db.commit()

    return {
        "evidence_id": evidence.id,
        "evidence_number": evidence.evidence_number,
        "processing_status": "COMPLETED",
        "artifacts_count": len(artifact_rows),
        "entities_mentions_count": mention_count,
        "timeline_events_count": tl_count,
        "warnings": outcome.warnings,
        "error_message": None,
    }
