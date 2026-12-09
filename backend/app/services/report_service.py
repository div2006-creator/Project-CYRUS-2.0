"""Structured Forensic PDF Report Generator powered by ReportLab."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import compute_file_sha256_streaming
from app.db.models import (
    AiObservation,
    AnomalyFinding,
    Case,
    Entity,
    EvidenceItem,
    EvidenceProcessingRun,
    InvestigationReport,
    Relationship,
    TimelineEvent,
)
from app.services.audit_service import record_audit_event
from app.services.case_service import get_case_or_404

NAVY = colors.HexColor("#0b172a")
SLATE = colors.HexColor("#1e293b")
ACCENT_CYAN = colors.HexColor("#0284c7")
ACCENT_GOLD = colors.HexColor("#b45309")
BORDER_GRAY = colors.HexColor("#cbd5e1")
ROW_ALT = colors.HexColor("#f8fafc")


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas rendering consistent 'Page X of Y' footers on every page."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, total_pages: int):
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#475569"))
        self.drawString(18 * mm, 10 * mm, "CYRUS 2.0 — Forensic Investigation Report (Surakshit Bharat Innovation Challenge)")
        self.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    """Safely render untrusted/plain text in a ReportLab Paragraph."""
    return Paragraph(escape(str(text if text is not None else "")).replace("\n", "<br/>"), style)


def _markup(rich_xml: str, style: ParagraphStyle) -> Paragraph:
    """Render trusted internal ReportLab XML markup (caller must escape dynamic values)."""
    return Paragraph(rich_xml, style)


def _styled_table(data: List[List[Any]], col_widths: List[float]) -> Table:
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def _generate_report_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    prefix = f"RPT-{year}-"
    count = db.scalar(
        select(func.count(InvestigationReport.id)).where(
            InvestigationReport.report_number.like(f"{prefix}%")
        )
    ) or 0
    seq = count + 1
    while True:
        cand = f"{prefix}{seq:04d}"
        if db.scalar(select(InvestigationReport.id).where(InvestigationReport.report_number == cand)) is None:
            return cand
        seq += 1


def generate_forensic_pdf_report(
    db: Session,
    *,
    case_id: UUID,
    title: Optional[str] = None,
    is_synthetic_demo: bool = False,
    generated_by: str = "investigator",
) -> InvestigationReport:
    """Compile case evidence, hashes, graph edges, timeline, anomalies, and observations into PDF."""
    settings = get_settings()
    case: Case = get_case_or_404(db, case_id)

    evidences = list(
        db.scalars(
            select(EvidenceItem)
            .where(EvidenceItem.case_id == case_id)
            .order_by(EvidenceItem.uploaded_at.asc())
        ).all()
    )
    ev_num_map = {e.id: e.evidence_number for e in evidences}

    runs = list(
        db.scalars(
            select(EvidenceProcessingRun)
            .join(EvidenceItem, EvidenceProcessingRun.evidence_id == EvidenceItem.id)
            .where(EvidenceItem.case_id == case_id)
            .order_by(EvidenceProcessingRun.started_at.asc())
        ).all()
    )
    entities = list(
        db.scalars(
            select(Entity)
            .where(Entity.case_id == case_id)
            .order_by(Entity.entity_type.asc(), Entity.display_label.asc())
        ).all()
    )
    ent_map = {e.id: e for e in entities}

    relationships = list(
        db.scalars(
            select(Relationship)
            .where(Relationship.case_id == case_id)
            .order_by(Relationship.classification.asc(), Relationship.created_at.asc())
        ).all()
    )
    timeline = list(
        db.scalars(
            select(TimelineEvent)
            .where(TimelineEvent.case_id == case_id)
            .order_by(TimelineEvent.event_timestamp.asc().nullslast(), TimelineEvent.created_at.asc())
        ).all()
    )
    anomalies = list(
        db.scalars(
            select(AnomalyFinding)
            .where(AnomalyFinding.case_id == case_id)
            .order_by(AnomalyFinding.severity.asc(), AnomalyFinding.detected_at.asc())
        ).all()
    )
    observations = list(
        db.scalars(
            select(AiObservation)
            .where(AiObservation.case_id == case_id)
            .order_by(AiObservation.created_at.asc())
        ).all()
    )

    report_id = uuid4()
    report_number = _generate_report_number(db)
    report_title = title.strip() if title else f"Forensic Investigation Report — {case.case_number}"
    now = datetime.now(timezone.utc)

    reports_dir = settings.reports_path / str(case.id)
    reports_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = reports_dir / f"{report_number}_{report_id.hex[:8]}.pdf"

    styles = getSampleStyleSheet()
    s_cover_title = ParagraphStyle(
        "CoverTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=22, textColor=NAVY, spaceAfter=8
    )
    s_cover_sub = ParagraphStyle(
        "CoverSub", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11, textColor=ACCENT_CYAN, spaceAfter=14
    )
    s_h1 = ParagraphStyle(
        "SectionH1", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=13, textColor=NAVY, spaceBefore=12, spaceAfter=6
    )
    s_body = ParagraphStyle(
        "BodyText", parent=styles["Normal"], fontName="Helvetica", fontSize=9, leading=13, textColor=SLATE
    )
    s_cell = ParagraphStyle(
        "CellText", parent=styles["Normal"], fontName="Helvetica", fontSize=7.5, leading=10, textColor=SLATE
    )
    s_hash = ParagraphStyle(
        "HashText", parent=styles["Normal"], fontName="Courier", fontSize=5.2, leading=7.5, textColor=SLATE
    )
    s_warn = ParagraphStyle(
        "WarnBanner",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=ACCENT_GOLD,
        backColor=colors.HexColor("#fef3c7"),
        borderPadding=6,
    )

    story: List[Any] = []

    # 1. REPORT COVER
    story.append(Spacer(1, 18 * mm))
    story.append(_p("CYRUS 2.0", s_cover_title))
    story.append(_p("Cyber Intelligence & Unified Evidence Analysis System", s_cover_sub))
    story.append(
        _p(
            "Surakshit Bharat Innovation Challenge | Bureau of Police Research & Development (BPR&D) / "
            "Central Detective Training Institute (CDTI), Ghaziabad, Ministry of Home Affairs, Government of India",
            s_body,
        )
    )
    story.append(Spacer(1, 10 * mm))
    story.append(_p(report_title, s_h1))
    if is_synthetic_demo:
        story.append(Spacer(1, 4 * mm))
        story.append(
            _p(
                "NOTICE: THIS REPORT WAS GENERATED USING SYNTHETIC DEMONSTRATION DATA ONLY.",
                s_warn,
            )
        )
    story.append(Spacer(1, 8 * mm))
    cover_meta = [
        [_p("Field", s_cell), _p("Value", s_cell)],
        [_p("Report Number", s_cell), _p(report_number, s_cell)],
        [_p("Report UUID", s_cell), _p(str(report_id), s_cell)],
        [_p("Case Number", s_cell), _p(case.case_number, s_cell)],
        [_p("Case Title", s_cell), _p(case.title, s_cell)],
        [_p("Lead Investigator", s_cell), _p(case.lead_investigator, s_cell)],
        [_p("Generated By", s_cell), _p(generated_by, s_cell)],
        [_p("Generated Timestamp (UTC)", s_cell), _p(now.isoformat(), s_cell)],
    ]
    story.append(_styled_table(cover_meta, [52 * mm, 120 * mm]))
    story.append(PageBreak())

    # 2. CASE INFORMATION & 3. INVESTIGATION OVERVIEW
    story.append(_p("1. Case Information & Investigation Overview", s_h1))
    story.append(
        _markup(
            f"<b>Case Number:</b> {escape(case.case_number)} &nbsp;|&nbsp; "
            f"<b>Status:</b> {escape(case.status)} &nbsp;|&nbsp; "
            f"<b>Lead Investigator:</b> {escape(case.lead_investigator)}",
            s_body,
        )
    )
    if case.description:
        story.append(Spacer(1, 2 * mm))
        story.append(_markup(f"<b>Description:</b> {escape(case.description)}", s_body))
    story.append(Spacer(1, 3 * mm))
    story.append(
        _markup(
            f"<b>Summary Counts:</b> {len(evidences)} Evidence Item(s), {len(entities)} Canonical Entity(ies), "
            f"{len(relationships)} Relationship(s), {len(timeline)} Timeline Event(s), "
            f"{len(anomalies)} Anomaly Lead(s), {len(observations)} Investigation Observation(s).",
            s_body,
        )
    )

    # 4. EVIDENCE INVENTORY & 5. SHA-256 HASHES
    story.append(_p("2. Evidence Inventory & SHA-256 Integrity Hashes", s_h1))
    if evidences:
        ev_rows = [[_p("EV #", s_cell), _p("Filename / Type", s_cell), _p("Size", s_cell), _p("SHA-256 Digest", s_cell), _p("Integrity / Status", s_cell)]]
        for e in evidences:
            ev_rows.append(
                [
                    _p(e.evidence_number, s_cell),
                    _p(f"{e.original_filename}\n({e.mime_type})", s_cell),
                    _p(f"{e.file_size_bytes} B", s_cell),
                    _p(e.sha256_hash, s_hash),
                    _p(f"{e.last_integrity_status}\nProc: {e.processing_status}", s_cell),
                ]
            )
        story.append(_styled_table(ev_rows, [18 * mm, 34 * mm, 14 * mm, 84 * mm, 24 * mm]))
    else:
        story.append(_p("No evidence items uploaded for this case.", s_body))

    # 6. EVIDENCE PROCESSING HISTORY
    story.append(_p("3. Evidence Processing History", s_h1))
    if runs:
        run_rows = [[_p("EV #", s_cell), _p("Stage", s_cell), _p("Status", s_cell), _p("Records", s_cell), _p("Timestamp (UTC)", s_cell)]]
        for r in runs[:40]:
            run_rows.append(
                [
                    _p(ev_num_map.get(r.evidence_id, str(r.evidence_id)[:8]), s_cell),
                    _p(r.stage, s_cell),
                    _p(r.status + (f"\n{r.error_message}" if r.error_message else ""), s_cell),
                    _p(str(r.records_extracted), s_cell),
                    _p(r.started_at.isoformat(), s_cell),
                ]
            )
        story.append(_styled_table(run_rows, [22 * mm, 48 * mm, 42 * mm, 18 * mm, 42 * mm]))
    else:
        story.append(_p("No processing runs recorded.", s_body))

    # 7. EXTRACTED ENTITIES
    story.append(_p("4. Extracted & Canonicalized Entities", s_h1))
    if entities:
        ent_rows = [[_p("Type", s_cell), _p("Display Label", s_cell), _p("Canonical Value", s_cell), _p("Observed Variants", s_cell), _p("Conf.", s_cell)]]
        for ent in entities[:60]:
            ent_rows.append(
                [
                    _p(ent.entity_type, s_cell),
                    _p(ent.display_label, s_cell),
                    _p(ent.canonical_value, s_cell),
                    _p(", ".join((ent.observed_variants or [])[:4]), s_cell),
                    _p(f"{ent.confidence_score:.2f}", s_cell),
                ]
            )
        story.append(_styled_table(ent_rows, [26 * mm, 38 * mm, 40 * mm, 54 * mm, 14 * mm]))
    else:
        story.append(_p("No entities extracted.", s_body))

    # 8. EVIDENCE-SUPPORTED RELATIONSHIPS
    story.append(_p("5. Evidence-Supported Relationships (Observed vs. Inferred)", s_h1))
    if relationships:
        rel_rows = [[_p("Class.", s_cell), _p("Source -> Relation -> Target", s_cell), _p("Source EV", s_cell), _p("Context", s_cell)]]
        for rel in relationships[:50]:
            s_lbl = ent_map[rel.source_entity_id].display_label if rel.source_entity_id in ent_map else str(rel.source_entity_id)
            t_lbl = ent_map[rel.target_entity_id].display_label if rel.target_entity_id in ent_map else str(rel.target_entity_id)
            rel_rows.append(
                [
                    _p(rel.classification, s_cell),
                    _p(f"{s_lbl} -[{rel.relationship_type}]-> {t_lbl}", s_cell),
                    _p(ev_num_map.get(rel.evidence_id, str(rel.evidence_id)[:8]), s_cell),
                    _p(rel.supporting_context[:180], s_cell),
                ]
            )
        story.append(_styled_table(rel_rows, [22 * mm, 64 * mm, 22 * mm, 64 * mm]))
    else:
        story.append(_p("No relationships extracted.", s_body))

    # 9. TIMELINE OF EVENTS
    story.append(_p("6. Chronological Timeline of Events", s_h1))
    if timeline:
        tl_rows = [[_p("Timestamp / Raw Date", s_cell), _p("TZ / Ambig.", s_cell), _p("Source Location", s_cell), _p("Event Description", s_cell)]]
        for t in timeline[:60]:
            ts_str = t.event_timestamp.isoformat() if t.event_timestamp else f"[UNDATED] {t.raw_date_text}"
            tz_str = f"TZ:{t.original_timezone or 'None'}\nAmbig:{t.is_ambiguous}"
            ev_ref = f"{ev_num_map.get(t.evidence_id, '')}\n{t.source_location}"
            tl_rows.append(
                [
                    _p(ts_str, s_cell),
                    _p(tz_str, s_cell),
                    _p(ev_ref, s_cell),
                    _p(f"{t.title}: {t.description[:180]}", s_cell),
                ]
            )
        story.append(_styled_table(tl_rows, [42 * mm, 24 * mm, 36 * mm, 70 * mm]))
    else:
        story.append(_p("No timeline events extracted.", s_body))

    # 10. DETECTED ANOMALIES
    story.append(_p("7. Detected Anomalies (Investigative Leads Only)", s_h1))
    if anomalies:
        anom_rows = [[_p("Sev. / Category", s_cell), _p("Rule & Title", s_cell), _p("Evidence Refs", s_cell), _p("Limitations", s_cell)]]
        for a in anomalies:
            ev_refs = ", ".join(ev_num_map.get(UUID(eid), eid[:8]) for eid in (a.supporting_evidence_ids or []))
            anom_rows.append(
                [
                    _p(f"{a.severity}\n{a.category}", s_cell),
                    _p(f"{a.detection_rule}\n{a.title}\n{a.description}", s_cell),
                    _p(ev_refs or "None", s_cell),
                    _p(a.limitations, s_cell),
                ]
            )
        story.append(_styled_table(anom_rows, [32 * mm, 64 * mm, 24 * mm, 52 * mm]))
    else:
        story.append(_p("No anomaly leads met configured thresholds.", s_body))

    # 11. AI OBSERVATIONS & 12. SUPPORTING EVIDENCE REFERENCES & 13. UNRESOLVED QUESTIONS
    story.append(_p("8. Investigation Observations (Facts, Inferences, Hypotheses & Unresolved Questions)", s_h1))
    grouped_order = ["FACT", "INFERENCE", "HYPOTHESIS", "UNRESOLVED"]
    for cls in grouped_order:
        items = [o for o in observations if o.classification == cls]
        heading = (
            "Unresolved Questions & Missing Information (UNRESOLVED)"
            if cls == "UNRESOLVED"
            else f"Classification: {cls}"
        )
        story.append(_markup(f"<b>{escape(heading)}</b>", s_body))
        if items:
            obs_rows = [[_p("Topic / Method", s_cell), _p("Observation & Uncertainty", s_cell), _p("Supporting Evidence", s_cell)]]
            for o in items:
                ev_refs = ", ".join(ev_num_map.get(UUID(eid), eid[:8]) for eid in (o.supporting_evidence_ids or []))
                obs_rows.append(
                    [
                        _p(f"{o.topic}\n{o.generation_method}", s_cell),
                        _p(f"{o.title}\n{o.explanation}\nUncertainty: {o.uncertainty_explanation}", s_cell),
                        _p(ev_refs or "None", s_cell),
                    ]
                )
            story.append(_styled_table(obs_rows, [34 * mm, 108 * mm, 30 * mm]))
        else:
            story.append(_p(f"No {cls} observations recorded.", s_body))
        story.append(Spacer(1, 3 * mm))

    # 14. TECHNICAL LIMITATIONS
    story.append(_p("9. Technical Limitations & Methodological Scope", s_h1))
    limitations_list = [
        "Tesseract OCR binary availability: When Tesseract is unavailable on the host, image OCR is skipped gracefully and only Pillow EXIF/GPS metadata is extracted.",
        "Scanned image-only PDFs without embedded selectable text will not produce extracted text unless OCR is available and configured.",
        "spaCy NER (en_core_web_sm) may miss uncommon or transliterated South Asian names in unformatted narrative prose; deterministic regexes and structured CSV/JSON column hints complement NER.",
        "Deterministic anomaly rules use configurable heuristic thresholds; detected anomalies are investigative leads, not proof of wrongdoing or legal guilt.",
        "INFERRED relationships and HYPOTHESIS observations require independent investigator corroboration.",
    ]
    for idx, lim in enumerate(limitations_list, start=1):
        story.append(_p(f"{idx}. {lim}", s_body))

    # 15. REPORT GENERATION METADATA
    story.append(_p("10. Report Generation Metadata", s_h1))
    gen_modes = sorted({o.generation_method for o in observations}) or ["DETERMINISTIC"]
    story.append(
        _p(
            f"Report Number: {escape(report_number)} | Report ID: {report_id} | "
            f"Generation Modes: {', '.join(gen_modes)} | Generated At (UTC): {now.isoformat()}",
            s_body,
        )
    )

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=report_title,
        author=generated_by,
    )
    doc.build(story, canvasmaker=NumberedCanvas)

    pdf_sha256 = compute_file_sha256_streaming(pdf_path)
    pdf_size = pdf_path.stat().st_size

    summary_payload: Dict[str, Any] = {
        "case_number": case.case_number,
        "evidence_count": len(evidences),
        "entity_count": len(entities),
        "observed_relationships": sum(1 for r in relationships if r.classification == "OBSERVED"),
        "inferred_relationships": sum(1 for r in relationships if r.classification == "INFERRED"),
        "timeline_events": len(timeline),
        "anomalies": len(anomalies),
        "observations_by_classification": {
            cls: sum(1 for o in observations if o.classification == cls) for cls in grouped_order
        },
        "unresolved_questions": [
            o.title for o in observations if o.classification == "UNRESOLVED"
        ],
    }

    report = InvestigationReport(
        id=report_id,
        case_id=case.id,
        report_number=report_number,
        title=report_title,
        is_synthetic_demo=is_synthetic_demo,
        generated_by=generated_by,
        generation_mode=", ".join(gen_modes),
        pdf_path=str(pdf_path),
        pdf_sha256=pdf_sha256,
        pdf_size_bytes=pdf_size,
        summary_json=summary_payload,
        generated_at=now,
    )
    db.add(report)
    record_audit_event(
        db,
        action="REPORT_GENERATED",
        actor=generated_by,
        case_id=case.id,
        details={
            "report_number": report_number,
            "report_id": str(report_id),
            "pdf_sha256": pdf_sha256,
            "pdf_size_bytes": pdf_size,
            "is_synthetic_demo": is_synthetic_demo,
        },
    )
    db.commit()
    db.refresh(report)
    return report
