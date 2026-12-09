"""Persistent chain-of-custody audit logging service."""

from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditLog


def record_audit_event(
    db: Session,
    *,
    action: str,
    actor: str = "system",
    case_id: Optional[UUID] = None,
    evidence_id: Optional[UUID] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """Append an immutable audit log record to the current DB session."""
    entry = AuditLog(
        case_id=case_id,
        evidence_id=evidence_id,
        actor=actor,
        action=action,
        details_json=details or {},
    )
    db.add(entry)
    return entry


def list_audit_logs(
    db: Session,
    *,
    case_id: Optional[UUID] = None,
    evidence_id: Optional[UUID] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[AuditLog]:
    """Query persistent audit logs ordered newest-first."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if case_id is not None:
        stmt = stmt.where(AuditLog.case_id == case_id)
    if evidence_id is not None:
        stmt = stmt.where(AuditLog.evidence_id == evidence_id)
    stmt = stmt.limit(limit).offset(offset)
    return list(db.scalars(stmt).all())
