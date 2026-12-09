"""Generate the deterministic synthetic forensic case bundle: sample_data/CYRUS-DEMO-001/."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Dict, List

import pymupdf  # PyMuPDF

ROOT_DIR = Path(__file__).resolve().parent
CASE_DIR = ROOT_DIR / "CYRUS-DEMO-001"
SYNTHETIC_BANNER = "SYNTHETIC DEMONSTRATION DATA - FICTIONAL CASE FOR CYRUS 2.0 HACKATHON DEMO"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_fir_pdf(out_path: Path) -> None:
    doc = pymupdf.open()
    page1 = doc.new_page(width=595, height=842)
    page1_lines = [
        SYNTHETIC_BANNER,
        "======================================================================",
        "FIRST INFORMATION REPORT (SYNTHETIC TRAINING & DEMO RECORD)",
        "Case Reference: CYRUS-DEMO-001 | PS Cyber Crime Unit (Fictional)",
        "Report Timestamp: 2026-04-07 10:30:00 +05:30",
        "Investigating Officer: Insp. Arvind Nair (Demo Role)",
        "",
        "1. COMPLAINANT DETAILS (FICTIONAL):",
        "   Name: Ananya Verma",
        "   Phone: +91 98200 01100",
        "   Email: ananya.verma.demo@syntheticmail.in",
        "   Location: Indiranagar, Bengaluru",
        "   Account No.: 309000001100",
        "",
        "2. PRELIMINARY STATEMENT & TIMELINE:",
        "   On 2026-04-02 at 01:45:00 +05:30, complainant Ananya Verma reported an",
        "   unauthorized digital transfer of INR 15,000 via reference UTR20260402991001",
        "   from account 309000001100 to account 918000001122 after receiving a spoofed",
        "   KYC verification call.",
        "",
        "3. SUSPECTED INTERMEDIARY & MULE ACCOUNTS (SYNTHETIC):",
        "   Preliminary bank response indicates Rohan Deshmukh used phone +91 9811002233",
        "   during the onboarding call from Sector 18, Noida.",
        "   Suspect Email: rohan.deshmukh.demo@syntheticmail.in",
        "   Primary Suspect Account: 918000001122 (IFSC: HDFC0001842)",
        "   Downstream Beneficiary Identified in Ledger: Kiran Mehta",
        "   Beneficiary Account: 409000008844 (IFSC: SBIN0004123)",
        "   Beneficiary Phone: +91 98330 04455 | Location: Kavi Nagar, Ghaziabad",
    ]
    page1.insert_text((42, 48), "\n".join(page1_lines), fontsize=10.5, fontname="helv")

    page2 = doc.new_page(width=595, height=842)
    page2_lines = [
        SYNTHETIC_BANNER,
        "======================================================================",
        "PAGE 2 - SEIZURE & FORENSIC PRESERVATION MEMO (FICTIONAL)",
        "",
        "4. DIGITAL ARTIFACTS COLLECTED FOR UNIFIED ANALYSIS:",
        "   - Telecom CDR Extract (cdr_records.csv) covering 2026-04-02 to 2026-04-06",
        "   - Bank Transfer Ledger Extract (bank_transactions.csv) including UTR20260406991006",
        "   - Preserved Complaint Email Thread (email_records.txt)",
        "   - Supplementary KYC & Device Telemetry Export (supplementary_evidence.json)",
        "",
        "5. INVESTIGATIVE NOTES:",
        "   No direct physical device seizure occurred on 2026-04-07. Notice that all",
        "   account holders and phone attributions above require independent KYC",
        "   verification before judicial attribution.",
        "   Note: Suspect email records reference an unconfirmed date in early April 2026.",
        "",
        "   END OF SYNTHETIC FIR DOCUMENT - NOT FOR REAL OPERATIONAL USE",
    ]
    page2.insert_text((42, 48), "\n".join(page2_lines), fontsize=10.5, fontname="helv")

    # Deterministic metadata where supported
    doc.set_metadata(
        {
            "title": "CYRUS-DEMO-001 Synthetic FIR Report",
            "author": "CYRUS 2.0 Synthetic Dataset Generator",
            "subject": SYNTHETIC_BANNER,
            "creator": "PyMuPDF",
            "producer": "CYRUS 2.0",
            "creationDate": "D:20260407103000+05'30'",
            "modDate": "D:20260407103000+05'30'",
        }
    )
    doc.save(str(out_path), deflate=True, garbage=4)
    doc.close()


def build_cdr_csv(out_path: Path) -> None:
    rows: List[List[str]] = [
        [
            "record_id",
            "timestamp",
            "caller_name",
            "caller",
            "callee_name",
            "callee",
            "duration_sec",
            "tower_location",
            "call_type",
            "data_classification",
        ],
        [
            "CDR-001",
            "2026-04-02T01:12:00+05:30",
            "Rohan Deshmukh",
            "+919811002233",
            "Ananya Verma",
            "+919820001100",
            "184",
            "Sector 18, Noida",
            "VOICE_OUT",
            "SYNTHETIC_DEMO",
        ],
        [
            "CDR-002",
            "2026-04-02T01:20:00+05:30",
            "Rohan Deshmukh",
            "+919811002233",
            "Kiran Mehta",
            "+919833004455",
            "92",
            "Sector 18, Noida",
            "VOICE_OUT",
            "SYNTHETIC_DEMO",
        ],
        [
            "CDR-003",
            "2026-04-02T01:28:00+05:30",
            "Rohan Deshmukh",
            "+919811002233",
            "Kiran Mehta",
            "+919833004455",
            "64",
            "Sector 18, Noida",
            "VOICE_OUT",
            "SYNTHETIC_DEMO",
        ],
        [
            "CDR-004",
            "2026-04-02T01:36:00+05:30",
            "Rohan Deshmukh",
            "+919811002233",
            "Kiran Mehta",
            "+919833004455",
            "118",
            "Sector 18, Noida",
            "VOICE_OUT",
            "SYNTHETIC_DEMO",
        ],
        [
            "CDR-005",
            "2026-04-02T14:02:00+05:30",
            "Rohan Deshmukh",
            "+919811002233",
            "Kiran Mehta",
            "+919833004455",
            "75",
            "Sector 18, Noida",
            "VOICE_OUT",
            "SYNTHETIC_DEMO",
        ],
        [
            "CDR-006",
            "2026-04-06T22:05:00+05:30",
            "Rohan Deshmukh",
            "+919811002233",
            "",
            "+919877009988",
            "142",
            "Kavi Nagar, Ghaziabad",
            "VOICE_OUT",
            "SYNTHETIC_DEMO",
        ],
        [
            "CDR-007",
            "2026-04-06T22:28:00+05:30",
            "Kiran Mehta",
            "+919833004455",
            "Rohan Deshmukh",
            "+919811002233",
            "55",
            "Kavi Nagar, Ghaziabad",
            "VOICE_IN",
            "SYNTHETIC_DEMO",
        ],
    ]
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)


def build_bank_csv(out_path: Path) -> None:
    rows: List[List[str]] = [
        [
            "utr",
            "txn_date",
            "account_holder",
            "from_account",
            "beneficiary",
            "to_account",
            "ifsc",
            "amount_inr",
            "channel",
            "status",
            "tower_location",
            "data_classification",
        ],
        [
            "UTR20260402991001",
            "2026-04-02T01:45:00+05:30",
            "Ananya Verma",
            "309000001100",
            "Rohan Deshmukh",
            "918000001122",
            "HDFC0001842",
            "15000",
            "IMPS",
            "SETTLED",
            "Indiranagar, Bengaluru",
            "SYNTHETIC_DEMO",
        ],
        [
            "UTR20260402991002",
            "2026-04-02T01:52:00+05:30",
            "Rohan Deshmukh",
            "918000001122",
            "Kiran Mehta",
            "409000008844",
            "SBIN0004123",
            "14500",
            "IMPS",
            "SETTLED",
            "Sector 18, Noida",
            "SYNTHETIC_DEMO",
        ],
        [
            "UTR20260402991003",
            "2026-04-02T02:05:00+05:30",
            "Rohan Deshmukh",
            "918000001122",
            "Kiran Mehta",
            "409000008844",
            "SBIN0004123",
            "16000",
            "IMPS",
            "SETTLED",
            "Sector 18, Noida",
            "SYNTHETIC_DEMO",
        ],
        [
            "UTR20260402991004",
            "2026-04-02T14:10:00+05:30",
            "Rohan Deshmukh",
            "918000001122",
            "Kiran Mehta",
            "409000008844",
            "SBIN0004123",
            "18500",
            "NEFT",
            "SETTLED",
            "Sector 18, Noida",
            "SYNTHETIC_DEMO",
        ],
        [
            "UTR20260402991005",
            "2026-04-02T16:30:00+05:30",
            "Rohan Deshmukh",
            "918000001122",
            "Kiran Mehta",
            "409000008844",
            "SBIN0004123",
            "19000",
            "NEFT",
            "SETTLED",
            "Sector 18, Noida",
            "SYNTHETIC_DEMO",
        ],
        [
            "UTR20260406991006",
            "2026-04-06T22:15:00+05:30",
            "Rohan Deshmukh",
            "918000001122",
            "Kiran Mehta",
            "409000008844",
            "SBIN0004123",
            "485000",
            "RTGS",
            "SETTLED",
            "Kavi Nagar, Ghaziabad",
            "SYNTHETIC_DEMO",
        ],
    ]
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows(rows)


def build_email_txt(out_path: Path) -> None:
    text = f"""{SYNTHETIC_BANNER}
======================================================================
EMAIL ARTIFACT 1 - FRAUD DISPUTE ESCALATION (SYNTHETIC)
From: ananya.verma.demo@syntheticmail.in
To: accounts.alert@fictionalbank.in
Date: 2026-04-02 09:15:00 +05:30
Subject: Unauthorized transfer UTR20260402991001 from account 309000001100

Hello Security Desk,
I am reporting an unauthorized debit of INR 15000 from my account 309000001100
at 01:45 IST today following a call from +91 9811002233. Please freeze downstream
settlement into account 918000001122.
Regards,
Ananya Verma (+91 9820001100)

----------------------------------------------------------------------
EMAIL ARTIFACT 2 - RECOVERED DRAFT / PARTIAL METADATA (SYNTHETIC)
From: rohan.deshmukh.demo@syntheticmail.in
To: kiran.mehta.demo@syntheticmail.in
Date: early April 2026 (exact timestamp unavailable in draft header)
Subject: Settlement confirmation for SBIN0004123 / 409000008844

Kiran Mehta,
Keep account 409000008844 (IFSC SBIN0004123) active in Kavi Nagar, Ghaziabad for
split clearing from 918000001122. Contact backup line +91 9877009988 after the
RTGS batch clears.
- Rohan Deshmukh (rohan.deshmukh.demo@syntheticmail.in)
"""
    out_path.write_text(text, encoding="utf-8")


def build_supplementary_json(out_path: Path) -> None:
    payload = {
        "disclaimer": SYNTHETIC_BANNER,
        "case_number": "CYRUS-DEMO-001",
        "generated_for": "Surakshit Bharat Innovation Challenge",
        "email_exchange_logs": [
            {
                "log_id": "MAIL-LOG-01",
                "timestamp": "2026-04-02T09:15:00+05:30",
                "sender_email": "ananya.verma.demo@syntheticmail.in",
                "receiver_email": "accounts.alert@fictionalbank.in",
                "subject": "Dispute UTR20260402991001",
            },
            {
                "log_id": "MAIL-LOG-02",
                "timestamp": "2026-04-06T22:10:00+05:30",
                "sender_email": "rohan.deshmukh.demo@syntheticmail.in",
                "receiver_email": "kiran.mehta.demo@syntheticmail.in",
                "subject": "RTGS Batch 409000008844",
            },
        ],
        "reserve_settlement_check": [
            {
                "utr": "UTR20260406991007",
                "txn_date": "2026-04-07T09:40:00+05:30",
                "account_holder": "Kiran Mehta",
                "from_account": "409000008844",
                "beneficiary": "Shell Holdings Demo",
                "to_account": "501000007733",
                "ifsc": "HDFC0001842",
                "amount_inr": "12500",
                "tower_location": "Kavi Nagar, Ghaziabad",
            }
        ],
        "subscriber_kyc_notes": [
            {
                "person": "Rohan Deshmukh",
                "phone": "+919811002233",
                "email": "rohan.deshmukh.demo@syntheticmail.in",
                "registered_city": "Sector 18, Noida",
                "verification_status": "SYNTHETIC_DEMO_RECORD",
            },
            {
                "person": "Kiran Mehta",
                "phone": "+919833004455",
                "email": "kiran.mehta.demo@syntheticmail.in",
                "registered_city": "Kavi Nagar, Ghaziabad",
                "verification_status": "SYNTHETIC_DEMO_RECORD",
            },
        ],
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def build_case_readme(out_path: Path) -> None:
    content = f"""# CYRUS-DEMO-001 — Digital Financial Fraud Investigation (Synthetic Dataset)

> **{SYNTHETIC_BANNER}**

## Case Overview

- **Case Number:** `CYRUS-DEMO-001`
- **Title:** Digital Financial Fraud Investigation
- **Scenario:** Spoofed KYC onboarding call leading to unauthorized IMPS debit, rapid multi-hop splitting, off-hours CDR coordination burst, a 4-day operational dormancy gap, and a high-value RTGS outlier transfer.

## Included Files

| File | Format | Purpose |
| :--- | :--- | :--- |
| `fir_report.pdf` | PDF (2 pages) | Synthetic cyber crime FIR and seizure memo linking complainant, suspect, phone attribution, and accounts |
| `cdr_records.csv` | CSV | 7 call detail records including an off-hours burst (`01:12–01:36 IST`) and an unattributed backup phone (`+919877009988`) |
| `bank_transactions.csv` | CSV | 6 financial ledger entries with repeated transfers and an INR 485,000 statistical outlier after a 96-hour gap |
| `email_records.txt` | TXT | Escalation email and recovered draft with an intentionally ambiguous partial date (`early April 2026`) |
| `supplementary_evidence.json` | JSON | Structured email headers, KYC cross-reference notes, and downstream transfer record |
| `manifest.json` | JSON | Exact byte sizes and SHA-256 checksums for all files in this bundle |

## Responsible Use Disclosure

All individuals, phone numbers, email addresses, bank accounts, IFSC codes, UTR numbers, and events are completely fictional and generated strictly for hackathon demonstration and automated QA verification.
"""
    out_path.write_text(content, encoding="utf-8")


def main() -> None:
    CASE_DIR.mkdir(parents=True, exist_ok=True)
    files_spec = [
        ("fir_report.pdf", "application/pdf", build_fir_pdf),
        ("cdr_records.csv", "text/csv", build_cdr_csv),
        ("bank_transactions.csv", "text/csv", build_bank_csv),
        ("email_records.txt", "text/plain", build_email_txt),
        ("supplementary_evidence.json", "application/json", build_supplementary_json),
        ("README.md", "text/markdown", build_case_readme),
    ]

    for filename, _, builder in files_spec:
        builder(CASE_DIR / filename)

    manifest_files: List[Dict[str, object]] = []
    for filename, mime_type, _ in files_spec:
        if filename == "README.md":
            continue
        p = CASE_DIR / filename
        manifest_files.append(
            {
                "filename": filename,
                "mime_type": mime_type,
                "size_bytes": p.stat().st_size,
                "sha256": sha256_file(p),
                "synthetic_notice": SYNTHETIC_BANNER,
            }
        )

    manifest = {
        "case_number": "CYRUS-DEMO-001",
        "title": "Digital Financial Fraud Investigation",
        "classification": "SYNTHETIC_DEMONSTRATION_DATA",
        "description": (
            "SYNTHETIC DEMONSTRATION CASE: Multi-channel financial fraud and CDR "
            "investigation bundle created for CYRUS 2.0 Surakshit Bharat Innovation Challenge."
        ),
        "evidence_files": manifest_files,
    }
    manifest_path = CASE_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Generated CYRUS-DEMO-001 bundle at {CASE_DIR}")
    for entry in manifest_files:
        print(f"  {entry['filename']}: {entry['size_bytes']} bytes | sha256={entry['sha256']}")


if __name__ == "__main__":
    main()
