"""Phase 3 tables: relationships, anomaly_findings, ai_observations, investigation_reports.

Revision ID: 0003_phase3_intelligence
Revises: 0002_phase2_intelligence
Create Date: 2026-12-08
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_phase3_intelligence"
down_revision: Union[str, Sequence[str], None] = "0002_phase2_intelligence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "relationships",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relationship_key", sa.String(length=128), nullable=False),
        sa.Column("source_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("relationship_type", sa.String(length=64), nullable=False),
        sa.Column("classification", sa.String(length=32), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("artifact_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("supporting_context", sa.Text(), nullable=False),
        sa.Column("properties_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["artifact_id"], ["extracted_artifacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_entity_id"], ["entities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_entity_id"], ["entities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("case_id", "relationship_key", name="uq_case_relationship_key"),
    )
    op.create_index(op.f("ix_relationships_artifact_id"), "relationships", ["artifact_id"], unique=False)
    op.create_index(op.f("ix_relationships_case_id"), "relationships", ["case_id"], unique=False)
    op.create_index(
        op.f("ix_relationships_classification"), "relationships", ["classification"], unique=False
    )
    op.create_index(
        op.f("ix_relationships_event_timestamp"), "relationships", ["event_timestamp"], unique=False
    )
    op.create_index(op.f("ix_relationships_evidence_id"), "relationships", ["evidence_id"], unique=False)
    op.create_index(
        op.f("ix_relationships_relationship_type"),
        "relationships",
        ["relationship_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_relationships_source_entity_id"),
        "relationships",
        ["source_entity_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_relationships_target_entity_id"),
        "relationships",
        ["target_entity_id"],
        unique=False,
    )

    op.create_table(
        "anomaly_findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("detection_rule", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "supporting_evidence_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("relevant_artifact_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("related_entity_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("confidence_explanation", sa.Text(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("thresholds_used", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_anomaly_findings_case_id"), "anomaly_findings", ["case_id"], unique=False
    )
    op.create_index(
        op.f("ix_anomaly_findings_category"), "anomaly_findings", ["category"], unique=False
    )
    op.create_index(
        op.f("ix_anomaly_findings_detected_at"), "anomaly_findings", ["detected_at"], unique=False
    )
    op.create_index(
        op.f("ix_anomaly_findings_severity"), "anomaly_findings", ["severity"], unique=False
    )

    op.create_table(
        "ai_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("classification", sa.String(length=32), nullable=False),
        sa.Column("topic", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column(
            "supporting_evidence_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "supporting_artifact_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("related_entity_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("uncertainty_explanation", sa.Text(), nullable=False),
        sa.Column("generation_method", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_observations_case_id"), "ai_observations", ["case_id"], unique=False)
    op.create_index(
        op.f("ix_ai_observations_classification"),
        "ai_observations",
        ["classification"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ai_observations_created_at"), "ai_observations", ["created_at"], unique=False
    )
    op.create_index(op.f("ix_ai_observations_topic"), "ai_observations", ["topic"], unique=False)

    op.create_table(
        "investigation_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("case_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("report_number", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("is_synthetic_demo", sa.Boolean(), nullable=False),
        sa.Column("generated_by", sa.String(length=128), nullable=False),
        sa.Column("generation_mode", sa.String(length=64), nullable=False),
        sa.Column("pdf_path", sa.Text(), nullable=False),
        sa.Column("pdf_sha256", sa.String(length=64), nullable=False),
        sa.Column("pdf_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("report_number"),
    )
    op.create_index(
        op.f("ix_investigation_reports_case_id"), "investigation_reports", ["case_id"], unique=False
    )
    op.create_index(
        op.f("ix_investigation_reports_generated_at"),
        "investigation_reports",
        ["generated_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_investigation_reports_report_number"),
        "investigation_reports",
        ["report_number"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_investigation_reports_report_number"), table_name="investigation_reports")
    op.drop_index(op.f("ix_investigation_reports_generated_at"), table_name="investigation_reports")
    op.drop_index(op.f("ix_investigation_reports_case_id"), table_name="investigation_reports")
    op.drop_table("investigation_reports")

    op.drop_index(op.f("ix_ai_observations_topic"), table_name="ai_observations")
    op.drop_index(op.f("ix_ai_observations_created_at"), table_name="ai_observations")
    op.drop_index(op.f("ix_ai_observations_classification"), table_name="ai_observations")
    op.drop_index(op.f("ix_ai_observations_case_id"), table_name="ai_observations")
    op.drop_table("ai_observations")

    op.drop_index(op.f("ix_anomaly_findings_severity"), table_name="anomaly_findings")
    op.drop_index(op.f("ix_anomaly_findings_detected_at"), table_name="anomaly_findings")
    op.drop_index(op.f("ix_anomaly_findings_category"), table_name="anomaly_findings")
    op.drop_index(op.f("ix_anomaly_findings_case_id"), table_name="anomaly_findings")
    op.drop_table("anomaly_findings")

    op.drop_index(op.f("ix_relationships_target_entity_id"), table_name="relationships")
    op.drop_index(op.f("ix_relationships_source_entity_id"), table_name="relationships")
    op.drop_index(op.f("ix_relationships_relationship_type"), table_name="relationships")
    op.drop_index(op.f("ix_relationships_evidence_id"), table_name="relationships")
    op.drop_index(op.f("ix_relationships_event_timestamp"), table_name="relationships")
    op.drop_index(op.f("ix_relationships_classification"), table_name="relationships")
    op.drop_index(op.f("ix_relationships_case_id"), table_name="relationships")
    op.drop_index(op.f("ix_relationships_artifact_id"), table_name="relationships")
    op.drop_table("relationships")
