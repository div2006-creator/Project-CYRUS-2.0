"""Graph analysis, relationship inspection, and shortest-path traversal routes."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Entity, EvidenceItem, ExtractedArtifact, Relationship
from app.db.session import get_db
from app.schemas.phase3 import (
    CaseGraphResponse,
    RelationshipDetailResponse,
    ShortestPathResponse,
)
from app.services import audit_service, case_service
from app.services.graph.network_analyzer import find_shortest_entity_path, get_case_graph
from app.services.graph.relationship_builder import build_case_relationships

router = APIRouter(tags=["Relationship Graph"])


def _ensure_relationships_built(db: Session, case_id: UUID, refresh: bool = False) -> None:
    if refresh:
        build_case_relationships(db, case_id=case_id)
        return
    rel_count = db.scalar(
        select(func.count(Relationship.id)).where(Relationship.case_id == case_id)
    ) or 0
    if rel_count == 0:
        art_count = db.scalar(
            select(func.count(ExtractedArtifact.id))
            .join(EvidenceItem, ExtractedArtifact.evidence_id == EvidenceItem.id)
            .where(EvidenceItem.case_id == case_id)
        ) or 0
        if art_count > 0:
            build_case_relationships(db, case_id=case_id)


@router.post(
    "/cases/{case_id}/graph/build",
    response_model=CaseGraphResponse,
    summary="Build or rebuild evidence-supported relationships and NetworkX graph metrics",
)
def build_graph(
    case_id: UUID,
    actor: str = Query(default="investigator"),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    rels = build_case_relationships(db, case_id=case_id)
    audit_service.record_audit_event(
        db,
        action="RELATIONSHIP_GRAPH_BUILT",
        actor=actor,
        case_id=case_id,
        details={"relationships_count": len(rels)},
    )
    db.commit()
    return get_case_graph(db, case_id=case_id, include_inferred=True)


@router.get(
    "/cases/{case_id}/graph",
    response_model=CaseGraphResponse,
    summary="Retrieve NetworkX graph nodes, edges, and centrality metrics for a case",
)
def get_graph(
    case_id: UUID,
    include_inferred: bool = Query(default=True),
    entity_type: Optional[str] = Query(default=None),
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    _ensure_relationships_built(db, case_id, refresh=refresh)
    return get_case_graph(
        db,
        case_id=case_id,
        include_inferred=include_inferred,
        entity_type=entity_type,
    )


@router.get(
    "/cases/{case_id}/relationships",
    response_model=List[RelationshipDetailResponse],
    summary="List evidence-supported relationships in a case",
)
def list_case_relationships(
    case_id: UUID,
    classification: Optional[str] = Query(default=None),
    relationship_type: Optional[str] = Query(default=None),
    entity_id: Optional[UUID] = Query(default=None),
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    _ensure_relationships_built(db, case_id, refresh=refresh)

    stmt = (
        select(Relationship, EvidenceItem.evidence_number, EvidenceItem.original_filename)
        .join(EvidenceItem, Relationship.evidence_id == EvidenceItem.id)
        .where(Relationship.case_id == case_id)
        .order_by(Relationship.event_timestamp.asc().nullslast(), Relationship.created_at.asc())
    )
    if classification:
        stmt = stmt.where(Relationship.classification == classification.upper())
    if relationship_type:
        stmt = stmt.where(Relationship.relationship_type == relationship_type.upper())
    if entity_id:
        stmt = stmt.where(
            (Relationship.source_entity_id == entity_id)
            | (Relationship.target_entity_id == entity_id)
        )

    rows = db.execute(stmt).all()
    entities = {e.id: e for e in db.scalars(select(Entity).where(Entity.case_id == case_id)).all()}

    results: List[RelationshipDetailResponse] = []
    for rel, ev_num, fname in rows:
        src = entities.get(rel.source_entity_id)
        tgt = entities.get(rel.target_entity_id)
        results.append(
            RelationshipDetailResponse(
                id=rel.id,
                case_id=rel.case_id,
                source_entity_id=rel.source_entity_id,
                source_label=src.display_label if src else str(rel.source_entity_id),
                source_entity_type=src.entity_type if src else "UNKNOWN",
                target_entity_id=rel.target_entity_id,
                target_label=tgt.display_label if tgt else str(rel.target_entity_id),
                target_entity_type=tgt.entity_type if tgt else "UNKNOWN",
                relationship_type=rel.relationship_type,
                classification=rel.classification,
                evidence_id=rel.evidence_id,
                evidence_number=ev_num,
                original_filename=fname,
                artifact_id=rel.artifact_id,
                event_timestamp=rel.event_timestamp,
                confidence_score=rel.confidence_score,
                weight=rel.weight,
                supporting_context=rel.supporting_context,
                properties_json=dict(rel.properties_json or {}),
                created_at=rel.created_at,
            )
        )
    return results


@router.get(
    "/relationships/{relationship_id}",
    response_model=RelationshipDetailResponse,
    summary="Retrieve full provenance details for a single relationship edge",
)
def get_relationship_detail(relationship_id: UUID, db: Session = Depends(get_db)):
    row = db.execute(
        select(Relationship, EvidenceItem.evidence_number, EvidenceItem.original_filename)
        .join(EvidenceItem, Relationship.evidence_id == EvidenceItem.id)
        .where(Relationship.id == relationship_id)
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Relationship '{relationship_id}' not found.",
        )

    rel, ev_num, fname = row
    src = db.get(Entity, rel.source_entity_id)
    tgt = db.get(Entity, rel.target_entity_id)
    return RelationshipDetailResponse(
        id=rel.id,
        case_id=rel.case_id,
        source_entity_id=rel.source_entity_id,
        source_label=src.display_label if src else str(rel.source_entity_id),
        source_entity_type=src.entity_type if src else "UNKNOWN",
        target_entity_id=rel.target_entity_id,
        target_label=tgt.display_label if tgt else str(rel.target_entity_id),
        target_entity_type=tgt.entity_type if tgt else "UNKNOWN",
        relationship_type=rel.relationship_type,
        classification=rel.classification,
        evidence_id=rel.evidence_id,
        evidence_number=ev_num,
        original_filename=fname,
        artifact_id=rel.artifact_id,
        event_timestamp=rel.event_timestamp,
        confidence_score=rel.confidence_score,
        weight=rel.weight,
        supporting_context=rel.supporting_context,
        properties_json=dict(rel.properties_json or {}),
        created_at=rel.created_at,
    )


@router.get(
    "/cases/{case_id}/paths",
    response_model=ShortestPathResponse,
    summary="Find shortest evidence-backed path between two entities using NetworkX",
)
def find_case_paths(
    case_id: UUID,
    source_entity_id: UUID = Query(...),
    target_entity_id: UUID = Query(...),
    directed: bool = Query(default=False),
    include_inferred: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    _ensure_relationships_built(db, case_id, refresh=False)
    return find_shortest_entity_path(
        db,
        case_id=case_id,
        source_entity_id=source_entity_id,
        target_entity_id=target_entity_id,
        directed=directed,
        include_inferred=include_inferred,
    )
