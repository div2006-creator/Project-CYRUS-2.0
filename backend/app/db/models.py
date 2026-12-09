"""Phase 1 & Phase 2 SQLAlchemy ORM models for CYRUS 2.0 digital forensics."""

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Case(Base):
    """Digital forensics investigation case container."""

    __tablename__ = "cases"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lead_investigator: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    evidence_items: Mapped[list["EvidenceItem"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    entities: Mapped[list["Entity"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    relationships: Mapped[list["Relationship"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    anomaly_findings: Mapped[list["AnomalyFinding"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    ai_observations: Mapped[list["AiObservation"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    investigation_reports: Mapped[list["InvestigationReport"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="case")


class EvidenceItem(Base):
    """Immutable original digital evidence item registered in the vault."""

    __tablename__ = "evidence_items"
    __table_args__ = (
        UniqueConstraint("case_id", "evidence_number", name="uq_case_evidence_number"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    uploaded_by: Mapped[str] = mapped_column(String(128), nullable=False, default="investigator")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    processing_status: Mapped[str] = mapped_column(String(32), nullable=False, default="UPLOADED")
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_integrity_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="VERIFIED_AT_INGEST"
    )
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    case: Mapped["Case"] = relationship(back_populates="evidence_items")
    processing_runs: Mapped[list["EvidenceProcessingRun"]] = relationship(
        back_populates="evidence",
        cascade="all, delete-orphan",
        order_by="EvidenceProcessingRun.started_at.desc()",
    )
    extracted_artifacts: Mapped[list["ExtractedArtifact"]] = relationship(
        back_populates="evidence",
        cascade="all, delete-orphan",
    )
    entity_mentions: Mapped[list["EntityMention"]] = relationship(
        back_populates="evidence",
        cascade="all, delete-orphan",
    )
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(
        back_populates="evidence",
        cascade="all, delete-orphan",
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(back_populates="evidence")


class EvidenceProcessingRun(Base):
    """Execution history for ingestion, hash verification, and extraction stages."""

    __tablename__ = "evidence_processing_runs"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    evidence_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("evidence_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    records_extracted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    evidence: Mapped["EvidenceItem"] = relationship(back_populates="processing_runs")


class ExtractedArtifact(Base):
    """Extracted text pages, structured rows, JSON records, EXIF, or OCR blocks."""

    __tablename__ = "extracted_artifacts"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    evidence_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("evidence_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    artifact_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    page_or_row_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    structured_data: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    char_offset_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    char_offset_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    evidence: Mapped["EvidenceItem"] = relationship(back_populates="extracted_artifacts")
    entity_mentions: Mapped[list["EntityMention"]] = relationship(
        back_populates="artifact", cascade="all, delete-orphan"
    )
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(
        back_populates="artifact", cascade="all, delete-orphan"
    )


class Entity(Base):
    """Canonicalized forensic entity aggregated across evidence items in a case."""

    __tablename__ = "entities"
    __table_args__ = (
        UniqueConstraint("case_id", "entity_type", "canonical_value", name="uq_case_entity_canonical"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    canonical_value: Mapped[str] = mapped_column(String(255), nullable=False)
    display_label: Mapped[str] = mapped_column(String(255), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    matching_reasons: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    observed_variants: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    attributes_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    case: Mapped["Case"] = relationship(back_populates="entities")
    mentions: Mapped[list["EntityMention"]] = relationship(
        back_populates="entity", cascade="all, delete-orphan"
    )


class EntityMention(Base):
    """Exact source provenance link for every entity occurrence in extracted artifacts."""

    __tablename__ = "entity_mentions"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    entity_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("evidence_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    artifact_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("extracted_artifacts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    matched_text: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(255), nullable=False)
    extractor_source: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    matching_reason: Mapped[str] = mapped_column(String(128), nullable=False)
    context_snippet: Mapped[str] = mapped_column(Text, nullable=False, default="")
    char_start: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    char_end: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    entity: Mapped["Entity"] = relationship(back_populates="mentions")
    evidence: Mapped["EvidenceItem"] = relationship(back_populates="entity_mentions")
    artifact: Mapped["ExtractedArtifact"] = relationship(back_populates="entity_mentions")


class TimelineEvent(Base):
    """Chronological event extracted from evidence with timezone & ambiguity tracking."""

    __tablename__ = "timeline_events"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evidence_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("evidence_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    artifact_id: Mapped[Optional[UUID]] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("extracted_artifacts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    event_timestamp: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    timestamp_precision: Mapped[str] = mapped_column(String(32), nullable=False)
    is_ambiguous: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    has_explicit_time: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    original_timezone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    raw_date_text: Mapped[str] = mapped_column(String(128), nullable=False)
    source_location: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    involved_entity_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    case: Mapped["Case"] = relationship(back_populates="timeline_events")
    evidence: Mapped["EvidenceItem"] = relationship(back_populates="timeline_events")
    artifact: Mapped[Optional["ExtractedArtifact"]] = relationship(back_populates="timeline_events")


class AuditLog(Base):
    """Persistent append-only chain-of-custody and system audit log."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    case_id: Mapped[Optional[UUID]] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    evidence_id: Mapped[Optional[UUID]] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("evidence_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    actor: Mapped[str] = mapped_column(String(128), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    case: Mapped[Optional["Case"]] = relationship(back_populates="audit_logs")
    evidence: Mapped[Optional["EvidenceItem"]] = relationship(back_populates="audit_logs")


class Relationship(Base):
    """Evidence-backed or explicitly marked analytical relationship between two entities."""

    __tablename__ = "relationships"
    __table_args__ = (
        UniqueConstraint("case_id", "relationship_key", name="uq_case_relationship_key"),
    )

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_key: Mapped[str] = mapped_column(String(128), nullable=False)
    source_entity_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_entity_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    classification: Mapped[str] = mapped_column(
        String(32), nullable=False, default="OBSERVED", index=True
    )
    evidence_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("evidence_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    artifact_id: Mapped[Optional[UUID]] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("extracted_artifacts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    event_timestamp: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.95)
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    supporting_context: Mapped[str] = mapped_column(Text, nullable=False, default="")
    properties_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    case: Mapped["Case"] = relationship(back_populates="relationships")
    source_entity: Mapped["Entity"] = relationship(foreign_keys=[source_entity_id])
    target_entity: Mapped["Entity"] = relationship(foreign_keys=[target_entity_id])
    evidence: Mapped["EvidenceItem"] = relationship()
    artifact: Mapped[Optional["ExtractedArtifact"]] = relationship()


class AnomalyFinding(Base):
    """Explainable deterministic investigative lead with explicit limitations."""

    __tablename__ = "anomaly_findings"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    detection_rule: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    relevant_artifact_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    related_entity_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    confidence_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    thresholds_used: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    case: Mapped["Case"] = relationship(back_populates="anomaly_findings")


class AiObservation(Base):
    """Evidence-grounded observation strictly classified as FACT, INFERENCE, HYPOTHESIS, or UNRESOLVED."""

    __tablename__ = "ai_observations"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    classification: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    supporting_artifact_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    related_entity_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    uncertainty_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    generation_method: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    case: Mapped["Case"] = relationship(back_populates="ai_observations")


class InvestigationReport(Base):
    """Generated forensic PDF report metadata and integrity digest."""

    __tablename__ = "investigation_reports"

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    case_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    is_synthetic_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    generated_by: Mapped[str] = mapped_column(String(128), nullable=False, default="investigator")
    generation_mode: Mapped[str] = mapped_column(String(64), nullable=False)
    pdf_path: Mapped[str] = mapped_column(Text, nullable=False)
    pdf_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    pdf_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    case: Mapped["Case"] = relationship(back_populates="investigation_reports")
