"""Phase 1 end-to-end integration tests against PostgreSQL and the Evidence Vault."""

import hashlib
import os
import stat
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_case_lifecycle_and_evidence_vault_end_to_end(client: TestClient):
    # 1. Create a synthetic investigation case
    custom_case_no = f"SBIC-TEST-{uuid4().hex[:8].upper()}"
    case_payload = {
        "title": "Synthetic UPI Fraud Investigation",
        "description": "Phase 1 integration test case using synthetic evidence.",
        "lead_investigator": "Insp. A. Sharma",
        "case_number": custom_case_no,
    }
    create_resp = client.post("/api/v1/cases", json=case_payload)
    assert create_resp.status_code == 201, create_resp.text
    case_data = create_resp.json()
    case_id = case_data["id"]
    assert case_data["case_number"] == custom_case_no
    assert case_data["evidence_count"] == 0

    # Duplicate case_number must return 409 Conflict
    dup_resp = client.post("/api/v1/cases", json=case_payload)
    assert dup_resp.status_code == 409

    # 2. Retrieve cases list and case detail
    list_resp = client.get("/api/v1/cases")
    assert list_resp.status_code == 200
    assert any(c["id"] == case_id for c in list_resp.json())

    detail_resp = client.get(f"/api/v1/cases/{case_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["case_number"] == custom_case_no

    # 3. Upload valid synthetic evidence files across all supported categories:
    #    PDF, TXT, CSV, JSON, PNG
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
    txt_bytes = b"Synthetic witness statement recorded at CDTI Ghaziabad.\nPhone: +91-9876543210\n"
    csv_bytes = b"caller,callee,timestamp,duration_sec\n+919876543210,+919811112222,2026-11-01T10:15:00Z,42\n"
    json_bytes = b'{"txn_id": "UTR-SYNTH-001", "amount_inr": 45000, "status": "SUCCESS"}'
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00"
        b"\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    samples = [
        ("fir_summary.pdf", pdf_bytes, "application/pdf"),
        ("witness_note.txt", txt_bytes, "text/plain"),
        ("cdr_records.csv", csv_bytes, "text/csv"),
        ("bank_txn.json", json_bytes, "application/json"),
        ("device_capture.png", png_bytes, "image/png"),
    ]

    uploaded_items = []
    for filename, content, content_type in samples:
        expected_sha256 = hashlib.sha256(content).hexdigest()
        up_resp = client.post(
            f"/api/v1/cases/{case_id}/evidence",
            files={"file": (filename, content, content_type)},
            data={"uploaded_by": "SI R. Verma", "notes": f"Synthetic {filename}"},
        )
        assert up_resp.status_code == 201, f"{filename} failed: {up_resp.text}"
        item = up_resp.json()
        assert item["original_filename"] == filename
        assert item["sha256_hash"] == expected_sha256
        assert item["file_size_bytes"] == len(content)
        assert item["evidence_number"].startswith("EV-")
        assert item["last_integrity_status"] == "VERIFIED_AT_INGEST"

        # Verify vaulted file exists, is byte-for-byte identical, and is read-only
        vault_path = Path(item["stored_path"])
        assert vault_path.is_file()
        assert vault_path.read_bytes() == content
        file_mode = os.stat(vault_path).st_mode
        assert not (file_mode & stat.S_IWRITE), "Vaulted original file must be read-only!"

        uploaded_items.append((item, content))

    # 4. Verify rejected uploads (disallowed extension & spoofed PDF header) & missing IDs
    bad_ext_resp = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext_resp.status_code == 400

    spoof_pdf_resp = client.post(
        f"/api/v1/cases/{case_id}/evidence",
        files={"file": ("fake.pdf", b"not actually a pdf", "application/pdf")},
    )
    assert spoof_pdf_resp.status_code == 400

    missing_ev_id = str(uuid4())
    assert client.get(f"/api/v1/evidence/{missing_ev_id}").status_code == 404
    assert client.get(f"/api/v1/evidence/{missing_ev_id}/history").status_code == 404
    assert client.get(f"/api/v1/evidence/{missing_ev_id}/download").status_code == 404
    assert client.post(f"/api/v1/evidence/{missing_ev_id}/verify-integrity").status_code == 404

    missing_case_id = str(uuid4())
    assert client.get(f"/api/v1/cases/{missing_case_id}").status_code == 404

    # 5. Verify integrity endpoint & download preservation across uploaded items
    for item, orig_content in uploaded_items:
        verify_resp = client.post(
            f"/api/v1/evidence/{item['id']}/verify-integrity",
            params={"actor": "Forensic Auditor"},
        )
        assert verify_resp.status_code == 200
        v_data = verify_resp.json()
        assert v_data["file_exists"] is True
        assert v_data["is_intact"] is True
        assert v_data["expected_sha256"] == v_data["computed_sha256"]
        assert v_data["integrity_status"] == "VERIFIED"

        dl_resp = client.get(f"/api/v1/evidence/{item['id']}/download")
        assert dl_resp.status_code == 200
        assert dl_resp.content == orig_content
        assert hashlib.sha256(dl_resp.content).hexdigest() == item["sha256_hash"]

    first_item, _ = uploaded_items[0]

    # 6. Verify processing history tracks INGESTION_HASH and HASH_VERIFICATION
    hist_resp = client.get(f"/api/v1/evidence/{first_item['id']}/history")
    assert hist_resp.status_code == 200
    stages = [run["stage"] for run in hist_resp.json()]
    assert "INGESTION_HASH" in stages
    assert "HASH_VERIFICATION" in stages

    # 7. Verify case counts updated accurately
    updated_case = client.get(f"/api/v1/cases/{case_id}").json()
    assert updated_case["evidence_count"] == len(samples)
    assert updated_case["verified_evidence_count"] == len(samples)
    assert updated_case["total_evidence_bytes"] == sum(len(c) for _, c, _ in samples)

    # 8. Verify persistent audit trail captures all events
    audit_resp = client.get(f"/api/v1/cases/{case_id}/audit-logs")
    assert audit_resp.status_code == 200
    actions = {entry["action"] for entry in audit_resp.json()}
    assert {
        "CASE_CREATED",
        "EVIDENCE_UPLOADED",
        "EVIDENCE_UPLOAD_REJECTED",
        "HASH_VERIFIED",
        "EVIDENCE_DOWNLOADED",
    }.issubset(actions)
