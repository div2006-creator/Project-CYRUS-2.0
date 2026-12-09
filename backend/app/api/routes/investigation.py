"""Hybrid AI investigation and grounded Q&A endpoints."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AiObservation
from app.db.session import get_db
from app.schemas.phase3 import (
    AiObservationResponse,
    AskQuestionRequest,
    InvestigateRequest,
    InvestigationRunResponse,
    OllamaStatusResponse,
)
from app.services import case_service
from app.services.ai.investigator import answer_investigator_question, run_case_investigation
from app.services.ai.ollama_client import check_ollama_availability
from app.services.graph.relationship_builder import build_case_relationships

router = APIRouter(tags=["AI Investigation"])


@router.get(
    "/ai/ollama-status",
    response_model=OllamaStatusResponse,
    summary="Check whether optional local Ollama service is available",
)
def get_ollama_status():
    stat = check_ollama_availability()
    return OllamaStatusResponse(
        available=stat.available,
        model=stat.model,
        reason=stat.reason,
    )


@router.post(
    "/cases/{case_id}/investigate",
    response_model=InvestigationRunResponse,
    summary="Generate evidence-grounded observations (FACT/INFERENCE/HYPOTHESIS/UNRESOLVED)",
)
def investigate_case(
    case_id: UUID,
    payload: Optional[InvestigateRequest] = Body(default=None),
    db: Session = Depends(get_db),
):
    req = payload or InvestigateRequest()
    case_service.get_case_or_404(db, case_id)
    build_case_relationships(db, case_id=case_id)
    result = run_case_investigation(
        db,
        case_id=case_id,
        use_ollama=req.use_ollama,
        actor=req.actor,
    )
    return InvestigationRunResponse(**result)


@router.post(
    "/cases/{case_id}/ask",
    response_model=AiObservationResponse,
    summary="Ask an investigator question strictly grounded in persisted case evidence",
)
def ask_investigator_question(
    case_id: UUID,
    payload: AskQuestionRequest,
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    return answer_investigator_question(
        db,
        case_id=case_id,
        question=payload.question,
        use_ollama=payload.use_ollama,
        actor=payload.actor,
    )


@router.get(
    "/cases/{case_id}/observations",
    response_model=List[AiObservationResponse],
    summary="List persisted AI investigation observations for a case",
)
def list_case_observations(
    case_id: UUID,
    classification: Optional[str] = Query(default=None),
    topic: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    case_service.get_case_or_404(db, case_id)
    stmt = (
        select(AiObservation)
        .where(AiObservation.case_id == case_id)
        .order_by(AiObservation.created_at.desc())
    )
    if classification:
        stmt = stmt.where(AiObservation.classification == classification.upper())
    if topic:
        stmt = stmt.where(AiObservation.topic == topic.upper())
    return list(db.scalars(stmt).all())
