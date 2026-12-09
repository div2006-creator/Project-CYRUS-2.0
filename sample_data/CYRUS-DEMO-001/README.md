# CYRUS-DEMO-001 — Digital Financial Fraud Investigation (Synthetic Dataset)

> **SYNTHETIC DEMONSTRATION DATA - FICTIONAL CASE FOR CYRUS 2.0 HACKATHON DEMO**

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
