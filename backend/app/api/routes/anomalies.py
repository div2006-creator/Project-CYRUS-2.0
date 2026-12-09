"""Deterministic explainable anomaly detection routes."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AnomalyFinding
from app.db.session import get_db
from app.schemas.phase3 import AnomalyFindingResponse, AnomalyThresholdsRequest
from app.services import case_service
from app.services.analysis.anomaly_detector import AnomalyThresholds, detect_case_anomalies
from app.services.graph.relationship_builder import build_case_relationships

router = APIRouter(tags=["Anomaly Detection"])


@router.post(
    "/cases/{case_id}/analyze-anomalies",
    response_model=List[AnomalyFindingResponse],
    summary="Run deterministic explainable anomaly detection across case evidence",
)
def analyze_case_anomalies(
    case_id: UUID,
    thresholds: Optional[AnomalyThresholdsRequest] = Body(default=None),
    actor: str = Query(default="investigator"),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    # Ensure graph relationships are up to date before running anomaly rules
    build_case_relationships(db, case_id=case_id)
    cfg = AnomalyThresholds(**thresholds.model_dump()) if thresholds else AnomalyThresholds()
    return detect_case_anomalies(db, case_id=case_id, thresholds=cfg, actor=actor)


@router.get(
    "/cases/{case_id}/anomalies",
    response_model=List[AnomalyFindingResponse],
    summary="List persisted anomaly leads for a case",
)
def list_case_anomalies(
    case_id: UUID,
    category: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    stmt = (
        select(AnomalyFinding)
        .where(AnomalyFinding.case_id == case_id)
        .order_by(AnomalyFinding.detected_at.desc())
    )
    if category:
        stmt = stmt.where(AnomalyFinding.category == category.upper())
    if severity:
        stmt = stmt.where(AnomalyFinding.severity == severity.upper())
    return list(db.scalars(stmt).all())


@router.get(
    "/anomalies/{anomaly_id}",
    response_model=AnomalyFindingResponse,
    summary="Retrieve a single anomaly finding with rule explanation and limitations",
)
def get_anomaly_detail(anomaly_id: UUID, db: Session = Depends(get_db)):
    finding = db.get(AnomalyFinding, anomaly_id)
    if finding is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Anomaly finding '{anomaly_id}' not found.",
        )
    return finding
