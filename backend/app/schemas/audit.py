"""Pydantic v2 schemas for persistent chain-of-custody audit logs."""

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AuditLogResponse(BaseModel):
    """Immutable audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: Optional[UUID]
    evidence_id: Optional[UUID]
    actor: str
    action: str
    details_json: Dict[str, Any]
    created_at: datetime
