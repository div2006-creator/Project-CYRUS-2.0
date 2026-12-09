"""Phase 2 end-to-end API integration tests against PostgreSQL."""

import hashlib
import io
from pathlib import Path
from uuid import uuid4

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def _build_synthetic_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    doc.set_metadata(
        {
            "title": "Synthetic Cyber Crime Complaint",
            "author": "Insp. A. Sharma",
            "creationDate": "D:20261101090000+05'30'",
        }
    )
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        (
            "Complainant Rahul Verma reported fraudulent transfer on 2026-11-01 09:30:00 IST.\n"
            "Caller Mr. Rahul Sharma used phone +91-98765-43210 and email rahul.s@example.com.\n"
            "Beneficiary Account No: 998877665544, IFSC SBIN0001234, UPI rahul.sharma@oksbi.\n"
            "Transaction reference UTR20261101998877 in Ghaziabad.\n"
            "Witness R. Sharma mentioned a prior meeting in November 2026."
        ),
    )
    data = doc.tobytes()
    doc.close()
    return data


def _build_synthetic_jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (32, 32), color=(40, 80, 120))
    exif = Image.Exif()
    exif[0x010F] = "Xiaomi"
    exif[0x0110] = "Redmi Note Test"
    exif[0x0132] = "2026:11:02 18:15:00"
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def test_phase2_full_pipeline_provenance_canonicalization_and_timeline(client: TestClient):
    case_no = f"SBIC-P2-{uuid4().hex[:6].upper()}"
    case_resp = client.post(
        "/api/v1/cases",
        json={
            "title": "Synthetic Multi-Evidence Cyber Fraud Case",
            "description": "Phase 2 end-to-end intelligence pipeline test.",
            "lead_investigator": "DSP K. Nair",
            "case_number": case_no,
        },
    )
    assert case_resp.status_code == 201
    case_id = case_resp.json()["id"]

    pdf_bytes = _build_synthetic_pdf_bytes()
    csv_bytes = (
        b"caller_name,caller,callee,tower_location,timestamp\n"
        b"Rahul Sharma,09876543210,+919811112222,Noida Sector 18,2026-11-01T09:15:00+05:30\n"
    )
    txt_bytes = (
        b"Follow-up note: Rahul Sharma contacted +91 9876543210 on 04/05/2026.\n"
        b"Earlier unverified note mentioned 14/11 without year.\n"
    )
    json_bytes = (
        b'{"transactions": [{"utr": "UTR20261101998877", "from_account": "998877665544", '
        b'"to_account": "112233445566", "amount_inr": 45000, "txn_date": "2026-11-01T10:05:00Z"}]}'
    )
    jpg_bytes = _build_synthetic_jpeg_bytes()

    uploads = [
        ("complaint.pdf", pdf_bytes, "application/pdf"),
        ("cdr.csv", csv_bytes, "text/csv"),
        ("memo.txt", txt_bytes, "text/plain"),
        ("ledger.json", json_bytes, "application/json"),
        ("evidence_photo.jpg", jpg_bytes, "image/jpeg"),
    ]

    uploaded_evidence = []
    for fname, raw, ctype in uploads:
        resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": (fname, raw, ctype)},
            data={"uploaded_by": "SI R. Verma"},
        )
        assert resp.status_code == 201, f"{fname}: {resp.text}"
        uploaded_evidence.append((resp.json(), raw))

    # Run batch processing across all case evidence
    proc_resp = client.post(f"/api/v1/cases/{case_id}/process-all")
    assert proc_resp.status_code == 200
    proc_results = proc_resp.json()
    assert len(proc_results) == len(uploads)
    for res in proc_results:
        assert res["processing_status"] == "COMPLETED"
        assert res["artifacts_count"] >= 1

    # Verify extracted artifacts endpoint for PDF & CSV
    pdf_item, _ = uploaded_evidence[0]
    art_resp = client.get(f"/api/v1/evidence/{pdf_item['id']}/artifacts")
    assert art_resp.status_code == 200
    art_types = {a["artifact_type"] for a in art_resp.json()}
    assert {"FILE_METADATA", "PDF_PAGE"}.issubset(art_types)

    # Verify duplicate phone canonicalization across PDF, CSV, and TXT (+919876543210)
    phones_resp = client.get(f"/api/v1/cases/{case_id}/entities", params={"entity_type": "PHONE"})
    assert phones_resp.status_code == 200
    phones = phones_resp.json()
    target_phone = next((p for p in phones if p["canonical_value"] == "+919876543210"), None)
    assert target_phone is not None
    assert target_phone["evidence_count"] == 3
    assert "CORROBORATED_ACROSS_MULTIPLE_EVIDENCE" in target_phone["matching_reasons"]

    # Inspect entity detail and verify source provenance for every mention
    phone_detail = client.get(f"/api/v1/entities/{target_phone['id']}").json()
    assert len(phone_detail["mentions"]) >= 3
    for m in phone_detail["mentions"]:
        assert m["evidence_id"]
        assert m["evidence_number"].startswith("EV-")
        assert m["original_filename"] in {"complaint.pdf", "cdr.csv", "memo.txt"}
        assert m["page_or_row_ref"]

    # Verify anti-fuzzy-merge rule for PERSON entities
    persons_resp = client.get(f"/api/v1/cases/{case_id}/entities", params={"entity_type": "PERSON"})
    assert persons_resp.status_code == 200
    person_canon_keys = {p["canonical_value"] for p in persons_resp.json()}
    assert "rahul sharma" in person_canon_keys
    assert "rahul verma" in person_canon_keys
    assert "r. sharma" in person_canon_keys  # Must NOT merge with rahul sharma

    # Verify transaction UTR deduplication across PDF and JSON
    txns = client.get(f"/api/v1/cases/{case_id}/entities", params={"entity_type": "TRANSACTION"}).json()
    utr_ent = next((t for t in txns if t["canonical_value"] == "UTR20261101998877"), None)
    assert utr_ent is not None
    assert utr_ent["evidence_count"] == 2

    # Verify chronological timeline ordering, timezone preservation, and ambiguous date handling
    tl_resp = client.get(f"/api/v1/cases/{case_id}/timeline")
    assert tl_resp.status_code == 200
    events = tl_resp.json()
    assert len(events) >= 5

    dated_events = [e for e in events if e["event_timestamp"] is not None]
    ambig_null_events = [e for e in events if e["event_timestamp"] is None]
    timestamps = [e["event_timestamp"] for e in dated_events]
    assert timestamps == sorted(timestamps), "Timeline events must be ordered chronologically!"
    assert any(e["original_timezone"] in {"IST", "+05:30", "+0530", "Z"} for e in dated_events)
    assert any(e["is_ambiguous"] is True for e in ambig_null_events)

    # Verify original evidence files remain unchanged and SHA-256 passes after all processing
    for item, orig_raw in uploaded_evidence:
        ver = client.post(f"/api/v1/evidence/{item['id']}/verify-integrity").json()
        assert ver["is_intact"] is True
        assert ver["computed_sha256"] == hashlib.sha256(orig_raw).hexdigest()
        assert Path(item["stored_path"]).read_bytes() == orig_raw

    # Verify corrupted PDF handling via direct processing run without crashing
    # Upload valid PDF header first, or test corrupted file detection via processing_service
    # Upload a malformed JSON? (Rejected at upload 400). Test truncated PDF accepted by header check:
    truncated_pdf = b"%PDF-1.4\n%truncated_corrupt_xref"
    trunc_up = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        files={"file": ("corrupt_body.pdf", truncated_pdf, "application/pdf")},
    )
    assert trunc_up.status_code == 201
    trunc_id = trunc_up.json()["id"]
    trunc_proc = client.post(f"/api/v1/evidence/{trunc_id}/process")
    assert trunc_proc.status_code == 200
    assert trunc_proc.json()["processing_status"] == "FAILED"
    assert trunc_proc.json()["error_message"]

    hist = client.get(f"/api/v1/evidence/{trunc_id}/history").json()
    assert any(r["stage"] == "TEXT_EXTRACTION" and r["status"] == "FAILED" for r in hist)
