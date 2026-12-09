"""Evidence-backed relationship extraction (OBSERVED vs INFERRED) with zero blind co-occurrence."""

import hashlib
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import (
    Entity,
    EntityMention,
    EvidenceItem,
    ExtractedArtifact,
    Relationship,
    TimelineEvent,
)
from app.services.nlp.canonicalizer import canonicalize_entity
from app.services.nlp.timeline_builder import parse_timestamp_preserving_tz

# Explicit sentence-level directional attribution patterns (only within same sentence/line)
_EXPLICIT_PHONE_ATTR_RE = re.compile(
    r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\s+(?:used|called\s+from|owns|registered)\s+(?:phone|mobile|number)?\s*((?:\+91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5})\b"
)
_EXPLICIT_CALLED_RE = re.compile(
    r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\s+(?:called|phoned|contacted)\s+((?:\+91[\s.-]?|0)?[6-9]\d{4}[\s.-]?\d{5})\b"
)


def _rel_key(
    source_id: UUID,
    target_id: UUID,
    rel_type: str,
    classification: str,
    evidence_id: UUID,
    artifact_id: Optional[UUID],
    ts_iso: str = "",
) -> str:
    raw = f"{source_id}|{target_id}|{rel_type}|{classification}|{evidence_id}|{artifact_id or ''}|{ts_iso}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]


def _lookup_entity(
    entity_index: Dict[Tuple[str, str], Entity],
    entity_type: str,
    raw_value: Optional[str],
) -> Optional[Entity]:
    if not raw_value or not str(raw_value).strip():
        return None
    canon = canonicalize_entity(entity_type, str(raw_value).strip())
    return entity_index.get((entity_type, canon.canonical_value))


def _first_nonempty(values: Dict[str, Any], keys: Tuple[str, ...]) -> Optional[str]:
    lower_map = {k.lower(): v for k, v in values.items()}
    for key in keys:
        val = lower_map.get(key)
        if val is not None and str(val).strip() and str(val).strip().lower() not in {"n/a", "na", "null", "none", "-"}:
            return str(val).strip()
    return None


def _extract_row_timestamp(values: Dict[str, Any]) -> Optional[datetime]:
    ts_str = _first_nonempty(values, ("timestamp", "txn_date", "date", "call_time", "created_at", "datetime", "event_time"))
    if not ts_str:
        return None
    dt, _, _, _, _ = parse_timestamp_preserving_tz(ts_str)
    return dt


def build_case_relationships(db: Session, *, case_id: UUID) -> List[Relationship]:
    """
    Recompute evidence-backed relationships for a case idempotently.
    Strictly distinguishes OBSERVED structured/explicit relationships from INFERRED attribution chains.
    Never links two entities solely due to document co-occurrence.
    """
    db.execute(delete(Relationship).where(Relationship.case_id == case_id))
    db.flush()

    entities = list(db.scalars(select(Entity).where(Entity.case_id == case_id)).all())
    entity_index: Dict[Tuple[str, str], Entity] = {
        (e.entity_type, e.canonical_value): e for e in entities
    }

    artifacts = list(
        db.execute(
            select(ExtractedArtifact, EvidenceItem)
            .join(EvidenceItem, ExtractedArtifact.evidence_id == EvidenceItem.id)
            .where(EvidenceItem.case_id == case_id)
            .order_by(EvidenceItem.uploaded_at.asc(), ExtractedArtifact.created_at.asc())
        ).all()
    )

    created_rels: Dict[str, Relationship] = {}

    def add_rel(
        *,
        src: Optional[Entity],
        tgt: Optional[Entity],
        rel_type: str,
        classification: str,
        evidence_id: UUID,
        artifact_id: Optional[UUID],
        event_ts: Optional[datetime],
        confidence: float,
        context: str,
        props: Optional[Dict[str, Any]] = None,
    ) -> None:
        if src is None or tgt is None or src.id == tgt.id:
            return
        ts_iso = event_ts.isoformat() if event_ts else ""
        rkey = _rel_key(src.id, tgt.id, rel_type, classification, evidence_id, artifact_id, ts_iso)
        if rkey in created_rels:
            return
        rel = Relationship(
            case_id=case_id,
            relationship_key=rkey,
            source_entity_id=src.id,
            target_entity_id=tgt.id,
            relationship_type=rel_type,
            classification=classification,
            evidence_id=evidence_id,
            artifact_id=artifact_id,
            event_timestamp=event_ts,
            confidence_score=confidence,
            weight=1.0,
            supporting_context=context[:500],
            properties_json=props or {},
        )
        db.add(rel)
        created_rels[rkey] = rel

    # 1. OBSERVED relationships from structured CSV / JSON rows & EXIF
    for art, ev in artifacts:
        sdata = art.structured_data or {}

        if art.artifact_type in {"CSV_ROW", "JSON_RECORD"}:
            values = sdata.get("values") if isinstance(sdata.get("values"), dict) else {}
            if not values:
                continue

            row_ts = _extract_row_timestamp(values)
            row_ref = f"{ev.evidence_number} ({art.page_or_row_ref})"

            # CDR / Communication structured columns
            caller_phone = _lookup_entity(
                entity_index, "PHONE", _first_nonempty(values, ("caller", "from_phone", "source_phone", "calling_number"))
            )
            callee_phone = _lookup_entity(
                entity_index, "PHONE", _first_nonempty(values, ("callee", "to_phone", "target_phone", "called_number"))
            )
            caller_person = _lookup_entity(
                entity_index, "PERSON", _first_nonempty(values, ("caller_name", "sender_name"))
            )
            callee_person = _lookup_entity(
                entity_index, "PERSON", _first_nonempty(values, ("callee_name", "receiver_name"))
            )
            tower_loc = _lookup_entity(
                entity_index, "LOCATION", _first_nonempty(values, ("tower_location", "cell_tower", "location", "city"))
            )
            dur_val = _first_nonempty(values, ("duration", "duration_sec", "duration_seconds"))
            call_props: Dict[str, Any] = {"source_ref": row_ref}
            if dur_val:
                call_props["duration_sec"] = dur_val

            if caller_phone and callee_phone:
                add_rel(
                    src=caller_phone,
                    tgt=callee_phone,
                    rel_type="CALLED",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.98,
                    context=f"Structured call record in {row_ref}: {art.raw_text[:220]}",
                    props=call_props,
                )
            if caller_person and caller_phone:
                add_rel(
                    src=caller_person,
                    tgt=caller_phone,
                    rel_type="ATTRIBUTED_PHONE",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.95,
                    context=f"Explicit caller attribution in {row_ref}: {art.raw_text[:220]}",
                    props={"source_ref": row_ref},
                )
            if callee_person and callee_phone:
                add_rel(
                    src=callee_person,
                    tgt=callee_phone,
                    rel_type="ATTRIBUTED_PHONE",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.95,
                    context=f"Explicit callee attribution in {row_ref}: {art.raw_text[:220]}",
                    props={"source_ref": row_ref},
                )
            if caller_phone and tower_loc:
                add_rel(
                    src=caller_phone,
                    tgt=tower_loc,
                    rel_type="LOCATED_AT_TOWER",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.94,
                    context=f"Cell/tower location record in {row_ref}: {art.raw_text[:220]}",
                    props={"source_ref": row_ref},
                )

            # Financial / Bank / UPI structured columns
            from_acct = _lookup_entity(
                entity_index, "BANK_ACCOUNT", _first_nonempty(values, ("from_account", "sender_account", "source_account", "payer_upi", "account"))
            )
            to_acct = _lookup_entity(
                entity_index, "BANK_ACCOUNT", _first_nonempty(values, ("to_account", "receiver_account", "beneficiary_account", "payee_upi"))
            )
            txn_ent = _lookup_entity(
                entity_index, "TRANSACTION", _first_nonempty(values, ("utr", "utr_no", "txn_id", "transaction_id", "reference_id"))
            )
            holder_person = _lookup_entity(
                entity_index, "PERSON", _first_nonempty(values, ("account_holder", "sender_name", "payer_name"))
            )
            benef_person = _lookup_entity(
                entity_index, "PERSON", _first_nonempty(values, ("beneficiary", "beneficiary_name", "receiver_name", "payee_name"))
            )
            ifsc_ent = _lookup_entity(entity_index, "BANK_ACCOUNT", _first_nonempty(values, ("ifsc",)))
            amt_val = _first_nonempty(values, ("amount_inr", "amount", "txn_amount"))
            fin_props: Dict[str, Any] = {"source_ref": row_ref}
            if amt_val:
                fin_props["amount"] = amt_val
            if txn_ent:
                fin_props["transaction_ref"] = txn_ent.canonical_value

            if from_acct and to_acct:
                add_rel(
                    src=from_acct,
                    tgt=to_acct,
                    rel_type="TRANSFERRED_FUNDS",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.98,
                    context=f"Structured financial transfer in {row_ref}: {art.raw_text[:220]}",
                    props=fin_props,
                )
            if from_acct and txn_ent:
                add_rel(
                    src=from_acct,
                    tgt=txn_ent,
                    rel_type="INITIATED_TRANSACTION",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.97,
                    context=f"Transaction originator record in {row_ref}: {art.raw_text[:220]}",
                    props=fin_props,
                )
            if txn_ent and to_acct:
                add_rel(
                    src=txn_ent,
                    tgt=to_acct,
                    rel_type="CREDITED_ACCOUNT",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.97,
                    context=f"Transaction beneficiary record in {row_ref}: {art.raw_text[:220]}",
                    props=fin_props,
                )
            if holder_person and from_acct:
                add_rel(
                    src=holder_person,
                    tgt=from_acct,
                    rel_type="ACCOUNT_HOLDER",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.95,
                    context=f"Explicit account holder in {row_ref}: {art.raw_text[:220]}",
                    props={"source_ref": row_ref},
                )
            if benef_person and to_acct:
                add_rel(
                    src=benef_person,
                    tgt=to_acct,
                    rel_type="BENEFICIARY_OF",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.95,
                    context=f"Explicit beneficiary in {row_ref}: {art.raw_text[:220]}",
                    props={"source_ref": row_ref},
                )
            if to_acct and ifsc_ent:
                add_rel(
                    src=to_acct,
                    tgt=ifsc_ent,
                    rel_type="ASSOCIATED_IFSC",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.94,
                    context=f"Account IFSC association in {row_ref}: {art.raw_text[:220]}",
                    props={"source_ref": row_ref},
                )
            if txn_ent and tower_loc:
                add_rel(
                    src=txn_ent,
                    tgt=tower_loc,
                    rel_type="RECORDED_AT_LOCATION",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.90,
                    context=f"Transaction location in {row_ref}: {art.raw_text[:220]}",
                    props=fin_props,
                )

            # Email structured columns
            from_email = _lookup_entity(
                entity_index, "EMAIL", _first_nonempty(values, ("sender_email", "from_email", "from"))
            )
            to_email = _lookup_entity(
                entity_index, "EMAIL", _first_nonempty(values, ("receiver_email", "to_email", "to"))
            )
            if from_email and to_email:
                add_rel(
                    src=from_email,
                    tgt=to_email,
                    rel_type="EMAILED",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=row_ts,
                    confidence=0.97,
                    context=f"Email header/record in {row_ref}: {art.raw_text[:220]}",
                    props={"source_ref": row_ref},
                )

        # EXIF Artist -> GPS location
        elif art.artifact_type == "IMAGE_EXIF":
            artist = _lookup_entity(entity_index, "PERSON", sdata.get("Artist"))
            lat, lon = sdata.get("gps_latitude"), sdata.get("gps_longitude")
            if artist and lat is not None and lon is not None:
                gps_ent = _lookup_entity(entity_index, "LOCATION", f"{lat}, {lon}")
                exif_ts = None
                for k in ("DateTimeOriginal", "DateTimeDigitized", "DateTime"):
                    if sdata.get(k):
                        exif_ts, _, _, _, _ = parse_timestamp_preserving_tz(str(sdata[k]))
                        break
                add_rel(
                    src=artist,
                    tgt=gps_ent,
                    rel_type="CAPTURED_AT",
                    classification="OBSERVED",
                    evidence_id=ev.id,
                    artifact_id=art.id,
                    event_ts=exif_ts,
                    confidence=0.93,
                    context=f"EXIF Artist and GPS coordinates in {ev.evidence_number} ({art.page_or_row_ref})",
                    props={"source_ref": f"{ev.evidence_number} ({art.page_or_row_ref})"},
                )

        # Explicit directional syntax in narrative text (PDF/TXT) — never mere co-occurrence
        elif art.artifact_type in {"PDF_PAGE", "TEXT_BLOCK", "IMAGE_OCR"}:
            text = art.raw_text or ""
            for regex, rtype in (
                (_EXPLICIT_PHONE_ATTR_RE, "ATTRIBUTED_PHONE"),
                (_EXPLICIT_CALLED_RE, "CONTACTED_NUMBER"),
            ):
                for m in regex.finditer(text):
                    person_ent = _lookup_entity(entity_index, "PERSON", m.group(1))
                    phone_ent = _lookup_entity(entity_index, "PHONE", m.group(2))
                    if person_ent and phone_ent:
                        add_rel(
                            src=person_ent,
                            tgt=phone_ent,
                            rel_type=rtype,
                            classification="OBSERVED",
                            evidence_id=ev.id,
                            artifact_id=art.id,
                            event_ts=None,
                            confidence=0.88,
                            context=f"Explicit text statement in {ev.evidence_number} ({art.page_or_row_ref}): \"{m.group(0)}\"",
                            props={"source_ref": f"{ev.evidence_number} ({art.page_or_row_ref})"},
                        )

    # 2. INFERRED relationships: Analytical 2-hop / 3-hop attribution bridges across observed edges
    # Example: If Person A -> ATTRIBUTED_PHONE -> Phone X and Phone X -> CALLED -> Phone Y
    # (or Phone Y -> ATTRIBUTED_PHONE <- Person B), derive an INFERRED contact link requiring verification.
    observed_list = list(created_rels.values())
    phone_owners: Dict[UUID, List[Relationship]] = {}
    acct_owners: Dict[UUID, List[Relationship]] = {}
    for r in observed_list:
        if r.relationship_type == "ATTRIBUTED_PHONE":
            phone_owners.setdefault(r.target_entity_id, []).append(r)
        elif r.relationship_type in {"ACCOUNT_HOLDER", "BENEFICIARY_OF"}:
            acct_owners.setdefault(r.target_entity_id, []).append(r)

    for r in observed_list:
        if r.relationship_type == "CALLED":
            for owner_rel in phone_owners.get(r.source_entity_id, []):
                # Person -> INFERRED_COMMUNICATED_WITH -> Callee Phone
                add_rel(
                    src=next((e for e in entities if e.id == owner_rel.source_entity_id), None),
                    tgt=next((e for e in entities if e.id == r.target_entity_id), None),
                    rel_type="INFERRED_CALLER_TO_NUMBER",
                    classification="INFERRED",
                    evidence_id=r.evidence_id,
                    artifact_id=r.artifact_id,
                    event_ts=r.event_timestamp,
                    confidence=0.72,
                    context=(
                        "Analytical bridge: phone attribution combined with call record "
                        "(requires verification that owner placed the call)."
                    ),
                    props={"derived_from_edge_types": ["ATTRIBUTED_PHONE", "CALLED"]},
                )
        elif r.relationship_type == "TRANSFERRED_FUNDS":
            for src_owner in acct_owners.get(r.source_entity_id, []):
                for dst_owner in acct_owners.get(r.target_entity_id, []):
                    add_rel(
                        src=next((e for e in entities if e.id == src_owner.source_entity_id), None),
                        tgt=next((e for e in entities if e.id == dst_owner.source_entity_id), None),
                        rel_type="INFERRED_FINANCIAL_COUNTERPARTIES",
                        classification="INFERRED",
                        evidence_id=r.evidence_id,
                        artifact_id=r.artifact_id,
                        event_ts=r.event_timestamp,
                        confidence=0.70,
                        context=(
                            "Analytical bridge: account holder and beneficiary attributions linked "
                            "across fund transfer record (requires verification)."
                        ),
                        props={"derived_from_edge_types": ["ACCOUNT_HOLDER", "TRANSFERRED_FUNDS", "BENEFICIARY_OF"]},
                    )

    db.commit()
    return list(created_rels.values())
