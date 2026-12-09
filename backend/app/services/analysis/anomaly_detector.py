"""Deterministic, explainable anomaly detection engine with configurable thresholds."""

import math
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from dateutil.tz import tzoffset

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import (
    AnomalyFinding,
    Entity,
    EntityMention,
    EvidenceItem,
    ExtractedArtifact,
    Relationship,
    TimelineEvent,
)
from app.services.audit_service import record_audit_event
from app.services.case_service import get_case_or_404


@dataclass
class AnomalyThresholds:
    """Configurable investigative lead thresholds (not universal legal standards)."""

    min_comm_frequency: int = 4
    burst_window_minutes: int = 30
    min_burst_interactions: int = 3
    off_hours_start: int = 0
    off_hours_end: int = 5
    min_repeated_transfers: int = 3
    min_txns_for_amount_stats: int = 5
    amount_zscore_threshold: float = 1.9
    min_evidence_sources_for_concentration: int = 3
    min_hub_degree: int = 4
    timeline_gap_hours: float = 72.0


def _to_original_local_dt(dt: datetime, orig_tz: Optional[str]) -> datetime:
    """Convert stored UTC TIMESTAMPTZ back to original timezone label when available."""
    if not orig_tz:
        return dt
    tz_up = orig_tz.strip().upper()
    if tz_up == "IST":
        return dt.astimezone(timezone(timedelta(hours=5, minutes=30)))
    if tz_up in {"Z", "UTC", "GMT"}:
        return dt.astimezone(timezone.utc)
    m = re.match(r"^([+-])(\d{2}):?(\d{2})$", tz_up)
    if m:
        sign = 1 if m.group(1) == "+" else -1
        offset = timedelta(hours=int(m.group(2)), minutes=int(m.group(3))) * sign
        return dt.astimezone(tzoffset(tz_up, int(offset.total_seconds())))
    return dt


def _parse_numeric_amount(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    cleaned = re.sub(r"[^\d.]", "", str(raw))
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def detect_case_anomalies(
    db: Session,
    *,
    case_id: UUID,
    thresholds: Optional[AnomalyThresholds] = None,
    actor: str = "investigator",
) -> List[AnomalyFinding]:
    """
    Run deterministic, explainable anomaly rules across persisted relationships,
    entities, and timeline events. Every anomaly is an investigative lead, never proof.
    """
    get_case_or_404(db, case_id)
    cfg = thresholds or AnomalyThresholds()

    db.execute(delete(AnomalyFinding).where(AnomalyFinding.case_id == case_id))
    db.flush()

    entities = {e.id: e for e in db.scalars(select(Entity).where(Entity.case_id == case_id)).all()}
    relationships = list(
        db.scalars(
            select(Relationship)
            .where(Relationship.case_id == case_id, Relationship.classification == "OBSERVED")
            .order_by(Relationship.event_timestamp.asc().nullslast())
        ).all()
    )
    mentions = list(
        db.execute(
            select(EntityMention, EvidenceItem.evidence_number)
            .join(EvidenceItem, EntityMention.evidence_id == EvidenceItem.id)
            .where(EvidenceItem.case_id == case_id)
        ).all()
    )
    timeline = list(
        db.scalars(
            select(TimelineEvent)
            .where(TimelineEvent.case_id == case_id)
            .order_by(TimelineEvent.event_timestamp.asc().nullslast())
        ).all()
    )

    findings: List[AnomalyFinding] = []
    now = datetime.now(timezone.utc)

    def add_finding(
        *,
        category: str,
        severity: str,
        rule: str,
        title: str,
        description: str,
        ev_ids: List[UUID],
        art_ids: List[Optional[UUID]],
        ent_ids: List[UUID],
        conf_expl: str,
        limitations: str,
        used_thresh: Dict[str, Any],
    ) -> None:
        findings.append(
            AnomalyFinding(
                case_id=case_id,
                category=category,
                severity=severity,
                detection_rule=rule,
                title=title[:255],
                description=description,
                supporting_evidence_ids=sorted({str(x) for x in ev_ids if x}),
                relevant_artifact_ids=sorted({str(x) for x in art_ids if x}),
                related_entity_ids=sorted({str(x) for x in ent_ids if x}),
                confidence_explanation=conf_expl,
                limitations=limitations,
                thresholds_used=used_thresh,
                detected_at=now,
            )
        )

    # ------------------------------------------------------------------
    # A. COMMUNICATION PATTERNS
    # ------------------------------------------------------------------
    comm_rels = [r for r in relationships if r.relationship_type in {"CALLED", "EMAILED"}]
    pair_comm: Dict[Tuple[UUID, UUID], List[Relationship]] = {}
    for r in comm_rels:
        pair_comm.setdefault((r.source_entity_id, r.target_entity_id), []).append(r)

    for (src_id, tgt_id), rlist in pair_comm.items():
        src_lbl = entities[src_id].display_label if src_id in entities else str(src_id)
        tgt_lbl = entities[tgt_id].display_label if tgt_id in entities else str(tgt_id)

        if len(rlist) >= cfg.min_comm_frequency:
            add_finding(
                category="COMMUNICATION_PATTERN",
                severity="MEDIUM" if len(rlist) < cfg.min_comm_frequency * 2 else "HIGH",
                rule="COMM_HIGH_FREQUENCY",
                title=f"High communication frequency between {src_lbl} and {tgt_lbl}",
                description=(
                    f"Observed {len(rlist)} communication records from {src_lbl} to {tgt_lbl}, "
                    f"meeting or exceeding the configured threshold of {cfg.min_comm_frequency}."
                ),
                ev_ids=[r.evidence_id for r in rlist],
                art_ids=[r.artifact_id for r in rlist],
                ent_ids=[src_id, tgt_id],
                conf_expl=f"Deterministic count of {len(rlist)} observed communication edges in extracted records.",
                limitations=(
                    "High call/message volume alone does not establish wrongdoing and may reflect routine personal "
                    "or business contact. Threshold is heuristic and configurable."
                ),
                used_thresh={"min_comm_frequency": cfg.min_comm_frequency},
            )

        # Burst detection within short window (requires valid timestamps)
        dated = sorted([r for r in rlist if r.event_timestamp is not None], key=lambda x: x.event_timestamp)
        if len(dated) >= cfg.min_burst_interactions:
            for i in range(len(dated)):
                window_rels = [dated[i]]
                for j in range(i + 1, len(dated)):
                    delta_min = (dated[j].event_timestamp - dated[i].event_timestamp).total_seconds() / 60.0
                    if delta_min <= cfg.burst_window_minutes:
                        window_rels.append(dated[j])
                    else:
                        break
                if len(window_rels) >= cfg.min_burst_interactions:
                    add_finding(
                        category="COMMUNICATION_PATTERN",
                        severity="MEDIUM",
                        rule="COMM_SHORT_WINDOW_BURST",
                        title=f"Rapid communication burst ({len(window_rels)} events within {cfg.burst_window_minutes}m)",
                        description=(
                            f"Observed {len(window_rels)} communications from {src_lbl} to {tgt_lbl} "
                            f"between {window_rels[0].event_timestamp.isoformat()} and "
                            f"{window_rels[-1].event_timestamp.isoformat()}."
                        ),
                        ev_ids=[r.evidence_id for r in window_rels],
                        art_ids=[r.artifact_id for r in window_rels],
                        ent_ids=[src_id, tgt_id],
                        conf_expl="Exact timestamp delta calculation over observed communication records.",
                        limitations=(
                            "Dropped calls, redials, or automated alerts can produce short-window bursts; "
                            "requires corroboration with call duration and content."
                        ),
                        used_thresh={
                            "burst_window_minutes": cfg.burst_window_minutes,
                            "min_burst_interactions": cfg.min_burst_interactions,
                        },
                    )
                    break

    # Off-hours communication check (evaluated in original_timezone when recorded)
    off_hours_events = []
    for ev in timeline:
        if ev.event_type == "CALL_RECORD" and ev.event_timestamp is not None and ev.has_explicit_time:
            local_dt = _to_original_local_dt(ev.event_timestamp, ev.original_timezone)
            if cfg.off_hours_start <= local_dt.hour < cfg.off_hours_end:
                off_hours_events.append(ev)
    if len(off_hours_events) >= 2:
        add_finding(
            category="COMMUNICATION_PATTERN",
            severity="LOW",
            rule="COMM_OFF_HOURS_ACTIVITY",
            title=f"Multiple off-hours call records ({len(off_hours_events)} between {cfg.off_hours_start:02d}:00–{cfg.off_hours_end:02d}:00)",
            description=(
                f"Detected {len(off_hours_events)} call records occurring during late-night hours "
                f"({cfg.off_hours_start:02d}:00–{cfg.off_hours_end:02d}:00 in stored timestamp timezone)."
            ),
            ev_ids=[ev.evidence_id for ev in off_hours_events],
            art_ids=[ev.artifact_id for ev in off_hours_events],
            ent_ids=[UUID(eid) for ev in off_hours_events for eid in (ev.involved_entity_ids or [])],
            conf_expl="Timestamp hour inspection on records with explicit time components.",
            limitations=(
                "Timezone discrepancies (e.g., UTC logs vs IST local time) or shift work can trigger this lead; "
                "verify original_timezone on each record."
            ),
            used_thresh={"off_hours_start": cfg.off_hours_start, "off_hours_end": cfg.off_hours_end},
        )

    # ------------------------------------------------------------------
    # B. FINANCIAL PATTERNS
    # ------------------------------------------------------------------
    fin_rels = [r for r in relationships if r.relationship_type == "TRANSFERRED_FUNDS"]
    pair_fin: Dict[Tuple[UUID, UUID], List[Relationship]] = {}
    amounts_with_rel: List[Tuple[float, Relationship]] = []

    for r in fin_rels:
        pair_fin.setdefault((r.source_entity_id, r.target_entity_id), []).append(r)
        amt = _parse_numeric_amount((r.properties_json or {}).get("amount"))
        if amt is not None:
            amounts_with_rel.append((amt, r))

    for (src_id, tgt_id), rlist in pair_fin.items():
        if len(rlist) >= cfg.min_repeated_transfers:
            src_lbl = entities[src_id].display_label if src_id in entities else str(src_id)
            tgt_lbl = entities[tgt_id].display_label if tgt_id in entities else str(tgt_id)
            add_finding(
                category="FINANCIAL_PATTERN",
                severity="HIGH" if len(rlist) >= cfg.min_repeated_transfers + 2 else "MEDIUM",
                rule="FIN_REPEATED_TRANSFERS",
                title=f"Repeated fund transfers ({len(rlist)}x) from {src_lbl} to {tgt_lbl}",
                description=(
                    f"Observed {len(rlist)} direct transfer records from account {src_lbl} to {tgt_lbl}, "
                    f"exceeding the configured threshold of {cfg.min_repeated_transfers}."
                ),
                ev_ids=[r.evidence_id for r in rlist],
                art_ids=[r.artifact_id for r in rlist],
                ent_ids=[src_id, tgt_id],
                conf_expl="Deterministic aggregation of OBSERVED TRANSFERRED_FUNDS edges.",
                limitations=(
                    "Repeated transfers can reflect installment payments, payroll, or legitimate vendor billing; "
                    "not proof of unlawful structuring."
                ),
                used_thresh={"min_repeated_transfers": cfg.min_repeated_transfers},
            )

    if len(amounts_with_rel) >= cfg.min_txns_for_amount_stats:
        vals = [a for a, _ in amounts_with_rel]
        mean = sum(vals) / len(vals)
        variance = sum((v - mean) ** 2 for v in vals) / len(vals)
        std = math.sqrt(variance)
        if std > 0:
            for amt, r in amounts_with_rel:
                z = (amt - mean) / std
                if z >= cfg.amount_zscore_threshold:
                    src_lbl = entities[r.source_entity_id].display_label if r.source_entity_id in entities else str(r.source_entity_id)
                    tgt_lbl = entities[r.target_entity_id].display_label if r.target_entity_id in entities else str(r.target_entity_id)
                    add_finding(
                        category="FINANCIAL_PATTERN",
                        severity="MEDIUM",
                        rule="FIN_STATISTICAL_AMOUNT_OUTLIER",
                        title=f"Elevated transaction amount ({amt:.2f}) between {src_lbl} and {tgt_lbl}",
                        description=(
                            f"Transaction amount {amt:.2f} deviates by z={z:.2f} standard deviations above "
                            f"the observed case mean ({mean:.2f}, n={len(vals)})."
                        ),
                        ev_ids=[r.evidence_id],
                        art_ids=[r.artifact_id],
                        ent_ids=[r.source_entity_id, r.target_entity_id],
                        conf_expl=f"Sample z-score ({z:.2f} >= {cfg.amount_zscore_threshold}) across n={len(vals)} extracted numeric amounts.",
                        limitations=(
                            "Small sample sizes (n < 30) and mixed currencies can skew mean/std statistics; "
                            "high-value transfers are common in legitimate commerce."
                        ),
                        used_thresh={
                            "min_txns_for_amount_stats": cfg.min_txns_for_amount_stats,
                            "amount_zscore_threshold": cfg.amount_zscore_threshold,
                        },
                    )

    # ------------------------------------------------------------------
    # C. ENTITY ACTIVITY
    # ------------------------------------------------------------------
    ent_evidence_map: Dict[UUID, set[UUID]] = {}
    ent_artifact_map: Dict[UUID, set[UUID]] = {}
    for m, _ in mentions:
        ent_evidence_map.setdefault(m.entity_id, set()).add(m.evidence_id)
        ent_artifact_map.setdefault(m.entity_id, set()).add(m.artifact_id)

    for ent_id, ev_set in ent_evidence_map.items():
        if len(ev_set) >= cfg.min_evidence_sources_for_concentration and ent_id in entities:
            ent = entities[ent_id]
            add_finding(
                category="ENTITY_ACTIVITY",
                severity="MEDIUM" if len(ev_set) == cfg.min_evidence_sources_for_concentration else "HIGH",
                rule="ENT_MULTI_SOURCE_CONCENTRATION",
                title=f"{ent.entity_type} '{ent.display_label}' appears across {len(ev_set)} distinct evidence files",
                description=(
                    f"Canonical entity {ent.display_label} ({ent.entity_type}) was extracted across "
                    f"{len(ev_set)} separate evidence items in this case."
                ),
                ev_ids=list(ev_set),
                art_ids=list(ent_artifact_map.get(ent_id, set())),
                ent_ids=[ent_id],
                conf_expl=f"Verified exact canonical matches across {len(ev_set)} independent uploaded files.",
                limitations=(
                    "Multi-file presence can occur naturally for victims, investigating officers, or common banks; "
                    "must be evaluated in context."
                ),
                used_thresh={"min_evidence_sources_for_concentration": cfg.min_evidence_sources_for_concentration},
            )

    # Hub node check on observed relationships
    neighbor_sets: Dict[UUID, set[UUID]] = {}
    hub_rels: Dict[UUID, List[Relationship]] = {}
    for r in relationships:
        neighbor_sets.setdefault(r.source_entity_id, set()).add(r.target_entity_id)
        neighbor_sets.setdefault(r.target_entity_id, set()).add(r.source_entity_id)
        hub_rels.setdefault(r.source_entity_id, []).append(r)
        hub_rels.setdefault(r.target_entity_id, []).append(r)

    for ent_id, nbrs in neighbor_sets.items():
        if len(nbrs) >= cfg.min_hub_degree and ent_id in entities:
            ent = entities[ent_id]
            rlist = hub_rels[ent_id]
            add_finding(
                category="ENTITY_ACTIVITY",
                severity="MEDIUM",
                rule="ENT_HIGH_DEGREE_HUB",
                title=f"High-degree graph hub: {ent.display_label} ({len(nbrs)} connected entities)",
                description=(
                    f"Entity {ent.display_label} ({ent.entity_type}) has direct observed relationships "
                    f"with {len(nbrs)} distinct entities in the investigation graph."
                ),
                ev_ids=[r.evidence_id for r in rlist],
                art_ids=[r.artifact_id for r in rlist],
                ent_ids=[ent_id],
                conf_expl=f"Graph degree count ({len(nbrs)} >= {cfg.min_hub_degree}) over OBSERVED edges.",
                limitations="Shared service numbers, bank branches, or merchant aggregators naturally form graph hubs.",
                used_thresh={"min_hub_degree": cfg.min_hub_degree},
            )

    # ------------------------------------------------------------------
    # D. TIMELINE PATTERNS
    # ------------------------------------------------------------------
    dated_tl = [ev for ev in timeline if ev.event_timestamp is not None]
    for idx in range(len(dated_tl) - 1):
        prev_ev, next_ev = dated_tl[idx], dated_tl[idx + 1]
        gap_hours = (next_ev.event_timestamp - prev_ev.event_timestamp).total_seconds() / 3600.0
        if gap_hours >= cfg.timeline_gap_hours:
            add_finding(
                category="TIMELINE_PATTERN",
                severity="LOW",
                rule="TL_SIGNIFICANT_GAP",
                title=f"Significant timeline gap of {gap_hours:.1f} hours between consecutive events",
                description=(
                    f"No dated events were observed between {prev_ev.event_timestamp.isoformat()} "
                    f"({prev_ev.raw_date_text}) and {next_ev.event_timestamp.isoformat()} ({next_ev.raw_date_text})."
                ),
                ev_ids=[prev_ev.evidence_id, next_ev.evidence_id],
                art_ids=[prev_ev.artifact_id, next_ev.artifact_id],
                ent_ids=[
                    UUID(x)
                    for x in (prev_ev.involved_entity_ids or []) + (next_ev.involved_entity_ids or [])
                ],
                conf_expl="Chronological delta computation between consecutive dated timeline events.",
                limitations=(
                    "Timeline gaps may simply reflect missing or uncollected evidence records rather than "
                    "inactivity or concealment."
                ),
                used_thresh={"timeline_gap_hours": cfg.timeline_gap_hours},
            )

    # Ambiguous/conflicting timestamp alerts
    ambig_tl = [ev for ev in timeline if ev.is_ambiguous]
    if ambig_tl:
        add_finding(
            category="TIMELINE_PATTERN",
            severity="LOW",
            rule="TL_AMBIGUOUS_TIMESTAMPS_PRESENT",
            title=f"{len(ambig_tl)} timeline reference(s) contain partial or ambiguous dates",
            description=(
                f"Detected {len(ambig_tl)} date references with missing year/time components or ambiguous "
                f"day-month ordering (e.g., '{ambig_tl[0].raw_date_text}')."
            ),
            ev_ids=[ev.evidence_id for ev in ambig_tl],
            art_ids=[ev.artifact_id for ev in ambig_tl],
            ent_ids=[],
            conf_expl="Deterministic date parser precision and ambiguity inspection.",
            limitations=(
                "Ambiguous dates were intentionally not auto-completed to prevent inventing timeline ordering; "
                "manual review of original documents is required."
            ),
            used_thresh={"flag_ambiguous_dates": True},
        )

    for f in findings:
        db.add(f)

    record_audit_event(
        db,
        action="ANOMALIES_ANALYZED",
        actor=actor,
        case_id=case_id,
        details={
            "findings_count": len(findings),
            "thresholds": asdict(cfg),
        },
    )
    db.commit()
    for f in findings:
        db.refresh(f)
    return findings
