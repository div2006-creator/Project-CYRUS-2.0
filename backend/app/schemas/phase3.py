"""Pydantic v2 schemas for Phase 3 Graph, Anomalies, Hybrid AI, and PDF Reports."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# --- Graph & Relationships ---
class GraphNodeResponse(BaseModel):
    id: str
    entity_type: str
    label: str
    canonical_value: str
    confidence_score: float
    mention_count: int
    evidence_count: int
    degree: int
    in_degree: int
    out_degree: int
    degree_centrality: float
    betweenness_centrality: float


class GraphEdgeResponse(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: str
    classification: str
    evidence_id: str
    evidence_number: str
    original_filename: str
    artifact_id: Optional[str]
    event_timestamp: Optional[datetime]
    confidence_score: float
    supporting_context: str
    properties_json: Dict[str, Any]


class CaseGraphResponse(BaseModel):
    case_id: UUID
    node_count: int
    edge_count: int
    observed_edge_count: int
    inferred_edge_count: int
    connected_components: int
    isolated_nodes: int
    nodes: List[GraphNodeResponse]
    edges: List[GraphEdgeResponse]


class RelationshipDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    source_entity_id: UUID
    source_label: str
    source_entity_type: str
    target_entity_id: UUID
    target_label: str
    target_entity_type: str
    relationship_type: str
    classification: str
    evidence_id: UUID
    evidence_number: str
    original_filename: str
    artifact_id: Optional[UUID]
    event_timestamp: Optional[datetime]
    confidence_score: float
    weight: float
    supporting_context: str
    properties_json: Dict[str, Any]
    created_at: datetime


class PathNodeSummary(BaseModel):
    id: str
    entity_type: str
    label: str


class PathHopResponse(BaseModel):
    from_entity_id: str
    from_label: str
    to_entity_id: str
    to_label: str
    relationship_id: str
    relationship_type: str
    classification: str
    evidence_id: str
    artifact_id: Optional[str]
    supporting_context: str


class ShortestPathResponse(BaseModel):
    case_id: UUID
    source_entity_id: UUID
    target_entity_id: UUID
    path_found: bool
    hop_count: int
    node_ids: List[str]
    nodes: List[PathNodeSummary]
    hops: List[PathHopResponse]


# --- Anomaly Detection ---
class AnomalyThresholdsRequest(BaseModel):
    min_comm_frequency: int = Field(default=4, ge=2, le=1000)
    burst_window_minutes: int = Field(default=30, ge=1, le=1440)
    min_burst_interactions: int = Field(default=3, ge=2, le=100)
    off_hours_start: int = Field(default=0, ge=0, le=23)
    off_hours_end: int = Field(default=5, ge=1, le=23)
    min_repeated_transfers: int = Field(default=3, ge=2, le=1000)
    min_txns_for_amount_stats: int = Field(default=5, ge=3, le=1000)
    amount_zscore_threshold: float = Field(default=1.9, ge=1.0, le=10.0)
    min_evidence_sources_for_concentration: int = Field(default=3, ge=2, le=100)
    min_hub_degree: int = Field(default=4, ge=2, le=500)
    timeline_gap_hours: float = Field(default=72.0, ge=1.0, le=8760.0)


class AnomalyFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    category: str
    severity: str
    detection_rule: str
    title: str
    description: str
    supporting_evidence_ids: List[str]
    relevant_artifact_ids: List[str]
    related_entity_ids: List[str]
    confidence_explanation: str
    limitations: str
    thresholds_used: Dict[str, Any]
    detected_at: datetime


# --- Hybrid AI Investigation ---
class InvestigateRequest(BaseModel):
    use_ollama: bool = True
    actor: str = Field(default="investigator", min_length=1, max_length=128)


class AskQuestionRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    use_ollama: bool = True
    actor: str = Field(default="investigator", min_length=1, max_length=128)


class AiObservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    classification: str
    topic: str
    title: str
    explanation: str
    supporting_evidence_ids: List[str]
    supporting_artifact_ids: List[str]
    related_entity_ids: List[str]
    uncertainty_explanation: str
    generation_method: str
    model_name: Optional[str]
    created_at: datetime


class InvestigationRunResponse(BaseModel):
    case_id: UUID
    generation_mode: str
    note: str
    observations: List[AiObservationResponse]


class OllamaStatusResponse(BaseModel):
    available: bool
    model: str
    reason: str


# --- Forensic PDF Reports ---
class ReportCreateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=255)
    is_synthetic_demo: bool = False
    generated_by: str = Field(default="investigator", min_length=1, max_length=128)


class InvestigationReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: UUID
    report_number: str
    title: str
    is_synthetic_demo: bool
    generated_by: str
    generation_mode: str
    pdf_path: str
    pdf_sha256: str
    pdf_size_bytes: int
    summary_json: Dict[str, Any]
    generated_at: datetime
