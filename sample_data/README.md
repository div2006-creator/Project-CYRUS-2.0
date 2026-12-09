# CYRUS 2.0 Synthetic Investigation Datasets

This directory contains fictional, internally consistent digital forensics datasets created for demonstrating **CYRUS 2.0 (Cyber Intelligence & Unified Evidence Analysis System)** at the **Surakshit Bharat Innovation Challenge**.

> **Disclaimer:** Every name, phone number, email address, bank account, IFSC code, UTR identifier, FIR number, and narrative in this folder is **100% synthetic demonstration data** and does not represent real individuals, complaints, or police records.

## Available Demo Case

- [`CYRUS-DEMO-001/`](./CYRUS-DEMO-001/README.md) — **Digital Financial Fraud Investigation** (FIR PDF, CDR CSV, Bank Transactions CSV, Email Records TXT, Supplementary JSON, and SHA-256 `manifest.json`).

## Quick Usage

1. Regenerate the synthetic bundle (if needed) and recompute verified SHA-256 digests:
   ```powershell
   backend\.venv\Scripts\python.exe sample_data\generate_demo_case.py
   ```
2. Seed `CYRUS-DEMO-001` idempotently into the running CYRUS 2.0 backend (`http://127.0.0.1:8000`):
   ```powershell
   backend\.venv\Scripts\python.exe sample_data\seed_demo_case.py
   ```
