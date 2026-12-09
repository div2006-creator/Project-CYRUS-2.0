# CYRUS 2.0 — Hackathon Demo Guide & Presentation Script

**Event:** Surakshit Bharat Innovation Challenge (BPR&D / CDTI Ghaziabad / MHA, Government of India)  
**Target Case Bundle:** `sample_data/CYRUS-DEMO-001/` (`Digital Financial Fraud Investigation`)  
**Estimated Live Demo Duration:** 5–7 minutes

> **Synthetic Data Notice:** All data inside `sample_data/CYRUS-DEMO-001/` is 100% synthetic demonstration data created solely for hackathon walkthroughs and QA validation.

---

## 1. Pre-Demo Startup Checklist (Windows PowerShell)

Run these steps cleanly from the repository root before presenting:

```powershell
# 1. Start PostgreSQL 16 via Docker Compose (host port 5433)
docker compose up -d --wait

# 2. Apply Alembic migrations (idempotent)
cd backend
.\.venv\Scripts\alembic.exe upgrade head
cd ..

# 3. Start FastAPI backend (Terminal 1)
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000

# 4. Seed CYRUS-DEMO-001 idempotently (Terminal 2)
backend\.venv\Scripts\python.exe sample_data\seed_demo_case.py

# 5. Start React Workspace (Terminal 3)
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open **`http://127.0.0.1:5173`** in Chrome or Edge. Confirm the Top Navigation Bar shows **`API & DB Online`** and either **`Deterministic Mode`** (if local Ollama is off) or **`Ollama: qwen2.5:7b-instruct`**.

---

## 2. Live 5–7 Minute Hackathon Narration Script

### **[0:00 – 0:45] Problem Statement & CYRUS 2.0 Vision**
- **Screen:** `Overview` (`/`) with `CYRUS-DEMO-001 — Digital Financial Fraud Investigation` selected.
- **Narration:**
  > "Cyber and financial investigations routinely span disconnected sources: FIR PDFs, telecom Call Detail Records, bank transfer ledgers, email threads, and JSON telemetry exports. Investigators spend hours manually cross-referencing phone numbers, accounts, and timestamps while maintaining strict chain-of-custody standards.
  > **CYRUS 2.0 — Cyber Intelligence & Unified Evidence Analysis System** unifies heterogeneous digital evidence into a verifiable, traceable intelligence workspace backed by PostgreSQL 16."
- **Point out on UI:** Top status badges (`API & DB Online`, `Deterministic Mode`), KPI counters, and `Extracted Entity Distribution` / `Evidence Processing Breakdown` charts.

### **[0:45 – 1:45] Immutable Evidence Vault & Chain of Custody**
- **Screen:** `Evidence Vault` (`/evidence`).
- **Action:** Show all 5 vaulted files (`fir_report.pdf`, `cdr_records.csv`, `bank_transactions.csv`, `email_records.txt`, `supplementary_evidence.json`). Click the Inspect (`Eye`) icon on `fir_report.pdf` and click **`Verify SHA-256`**.
- **Narration:**
  > "Every uploaded file is streamed into a read-only vault directory with its cryptographic SHA-256 hash recorded at ingestion. Original files are never altered. Clicking **Verify SHA-256** recomputes the live hash on disk and logs the check to our PostgreSQL audit trail. In the detail panel below, investigators can inspect exact extracted text chunks (`PDF_PAGE`, `CSV_ROW`, `JSON_RECORD`) and the complete processing run history."

### **[1:45 – 2:45] Entity Canonicalization & Cross-Evidence Provenance**
- **Screen:** `Entity Explorer` (`/entities`).
- **Action:** Select `+919811002233` or `Rohan Deshmukh`, showing cross-file mentions across the FIR PDF, CDR CSV, Bank CSV, Email TXT, and JSON export.
- **Narration:**
  > "CYRUS 2.0 combines spaCy NER with deterministic regex extractors for Indian mobile numbers (`+91`), IFSC codes, UTR transaction IDs, bank accounts, and emails. Our canonicalizer normalizes identifiers conservatively—notice we never blindly merge different people purely from partial name similarity—and links every entity mention back to its exact source file, page, or CSV row."

### **[2:45 – 3:45] Evidence-Backed Relationship Graph (`OBSERVED` vs. `INFERRED`)**
- **Screen:** `Relationship Graph` (`/graph`).
- **Action:** Toggle `Include INFERRED Links` or highlight an observed vs. inferred edge, then select **`Ananya Verma`** and **`Kiran Mehta`** in the **Shortest-Path Investigation (NetworkX)** bar and click **`Find Path`**.
- **Narration:**
  > "Instead of creating noisy co-occurrence graphs, CYRUS 2.0 distinguishes **OBSERVED** structured edges (solid lines—like `CALLED`, `TRANSFERRED_FUNDS`, `ATTRIBUTED_PHONE`) from **INFERRED** multi-hop analytical bridges (dashed lines—marked explicitly as requiring investigator verification). Using NetworkX shortest-path tracing, investigators can immediately see the evidence-backed chain from complainant `Ananya Verma` through intermediary accounts/phones to downstream beneficiary `Kiran Mehta`."

### **[3:45 – 4:45] Chronological Timeline & Explainable Anomaly Leads**
- **Screen:** `Timeline` (`/timeline`) -> then `Anomaly Detection` (`/anomalies`).
- **Action:** Show IST (`+05:30`) preservation, the `Temporal Event Density` chart, and scroll to the `Ambiguous / Partial Date` card (`early April 2026`). Switch to `Anomaly Detection` and inspect the detected leads.
- **Narration:**
  > "Our timeline reconstructs dated events while preserving original timezone offsets (`+05:30`) and isolating ambiguous or partial dates instead of inventing timestamps. Moving to **Anomaly Detection**, CYRUS 2.0 runs deterministic rules over observed records: flagging the off-hours call burst (`01:12–01:36 IST`), repeated transfers, the 96-hour dormancy gap, and the statistical INR 485,000 outlier—always clearly labeled as an investigative lead with explicit thresholds and limitations, never as automated proof."

### **[4:45 – 5:45] Hybrid AI Investigation, Hallucination Refusal & Prompt Guard**
- **Screen:** `AI Investigation` (`/investigation`).
- **Action:** Point out the **Deterministic Fallback** notice (`FACT`, `INFERENCE`, `HYPOTHESIS`). Ask a grounded question (`"What transfers involve account 918000001122?"`), then ask an unanswerable question (`"What is the suspect passport number?"`) to show explicit **`UNRESOLVED`** refusal.
- **Narration:**
  > "AI assistance works completely offline via deterministic synthesis when local Ollama is absent, and strictly separates **FACT**, **INFERENCE**, **HYPOTHESIS**, and **UNRESOLVED**. When asked something absent from evidence—like a passport number—CYRUS 2.0 refuses to speculate and returns **UNRESOLVED** rather than hallucinating. Embedded prompt-injection strings in evidence are also stripped before reaching any model context."

### **[5:45 – 6:30] Forensic PDF Report & Immutable Audit Trail**
- **Screen:** `Forensic Reports` (`/reports`) -> `Audit Logs` (`/audit`).
- **Action:** Download the generated PDF report and display the chronological audit log table.
- **Narration:**
  > "Finally, investigators compile everything into a SHA-256-indexed ReportLab forensic PDF preserving evidence hashes, observed vs. inferred links, timeline highlights, anomalies, and open questions—while every system action remains permanently auditable in PostgreSQL."

---

## 3. UI Screenshots (Captured from Live Application)

- `docs/screenshots/01_overview.png` — Case Overview & KPI Dashboard
- `docs/screenshots/02_investigations.png` — Case Registry & Creation Form
- `docs/screenshots/03_evidence_vault.png` — Immutable Vault, SHA-256 Verification & Extracted Artifacts
- `docs/screenshots/04_entity_explorer.png` — Canonical Entity Explorer & Provenance Mentions
- `docs/screenshots/05_relationship_graph.png` — Interactive Cytoscape Graph & NetworkX Shortest Path
- `docs/screenshots/06_timeline.png` — Chronological Timeline & Ambiguous Date Handling
- `docs/screenshots/07_anomalies.png` — Explainable Anomaly Leads & Threshold Limitations
- `docs/screenshots/08_ai_investigation.png` — Epistemic Classifications & Grounded Q&A
- `docs/screenshots/09_reports.png` — Forensic PDF Report Registry & Download
- `docs/screenshots/10_audit_logs.png` — Chronological Chain-of-Custody Audit Trail
