# CYRUS 2.0 — Cyber Intelligence & Unified Evidence Analysis System

**Surakshit Bharat Innovation Challenge**  
Bureau of Police Research and Development (BPR&D) / Central Detective Training Institute (CDTI), Ghaziabad  
Ministry of Home Affairs, Government of India

CYRUS 2.0 is an AI-powered Digital Forensics and Evidence Intelligence Platform built to help investigators ingest heterogeneous digital evidence, protect original evidence integrity via SHA-256 chain of custody, extract and correlate canonical entities across files, reconstruct event timelines, inspect evidence-backed relationship graphs, detect explainable anomaly leads, and compile auditable forensic PDF reports.

---

## Core Capabilities

- **Immutable Evidence Vault & Chain of Custody:** Streaming SHA-256 verification on upload and on-demand (`POST /evidence/{id}/verify-integrity`), read-only vault preservation, original untouched byte downloads, and persistent PostgreSQL `audit_logs`.
- **Modular Evidence Extraction:** `PyMuPDF` (`PDF`), `CSV`, `JSON`, `TXT`, and `Pillow` EXIF/GPS metadata (`PNG`/`JPG`/`TIFF`) with optional local Tesseract OCR fallback (`image_parser.py`).
- **Hybrid Entity Intelligence & Provenance:** Combines `spaCy` (`en_core_web_sm`) and deterministic forensic extractors (Indian mobile numbers, emails, bank accounts, IFSC, UTR/TXN IDs, PAN) with conservative canonicalization and exact `evidence_id` / `artifact_id` provenance.
- **Chronological Timeline Reconstruction:** Preserves original timezones (`+05:30`, `UTC`) and flags ambiguous/partial dates (`is_ambiguous=true`) without inventing missing timestamps.
- **NetworkX + Cytoscape Relationship Graph:** Strictly separates **OBSERVED** structured/explicit relationships (solid edges) from **INFERRED** analytical bridges (dashed edges requiring verification), with shortest-path tracing.
- **Explainable Anomaly Detection:** Deterministic, configurable rule engine covering off-hours activity, communication bursts, high-frequency calls, repeated transfers, statistical amount outliers, multi-source concentration, hub nodes, and timeline gaps—explicitly labeled as leads, never proof.
- **Hybrid AI Investigation Engine:** Runs fully offline in `DETERMINISTIC_FALLBACK` mode (with optional local Ollama enrichment), enforces strict separation of `FACT` / `INFERENCE` / `HYPOTHESIS` / `UNRESOLVED`, answers natural-language case questions strictly from evidence, and strips adversarial prompt-injection strings (`prompt_guard.py`).
- **Forensic PDF Report Generation:** Compiles structured `ReportLab` PDF dossiers containing SHA-256 digests, observed/inferred relationships, timelines, anomalies, AI classifications, open questions, and synthetic demo disclosures.

---

## Repository Layout

```text
Project-Cyrus-New-main/
├── backend/                  # FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL 16 backend
├── frontend/                 # React 18 + TypeScript + Vite + Tailwind CSS + Cytoscape.js workspace
├── sample_data/              # Synthetic demo dataset (CYRUS-DEMO-001) + generator & idempotent seeder
├── docs/                     # Architecture, API overview, Demo Guide & Script, Security, Limitations, Screenshots
├── legacy_cpp_scanner/       # Preserved original CYRUS 1.0 C++ LLM Security Firewall files (untouched)
├── docker-compose.yml        # PostgreSQL 16 database service (host port 5433)
└── .env.example              # Environment template
```

---

## Quick Start (Windows PowerShell)

### 1. Start PostgreSQL 16 via Docker Compose
```powershell
docker compose up -d --wait
```

### 2. Backend Setup & Database Migrations
```powershell
cd backend
uv venv --python 3.12
.\.venv\Scripts\Activate.ps1
uv pip install -r requirements.txt
python -m spacy download en_core_web_sm
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Health check: `http://127.0.0.1:8000/health` | Interactive Swagger UI: `http://127.0.0.1:8000/docs`

### 3. Seed Synthetic Demo Case (`CYRUS-DEMO-001`)
```powershell
backend\.venv\Scripts\python.exe sample_data\seed_demo_case.py
```
*(Idempotent: checks existing case number and SHA-256 digests so repeated runs never duplicate records or modify original files.)*

### 4. Frontend Workspace Setup & Launch
```powershell
npm --prefix frontend install
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```
Open **`http://127.0.0.1:5173`** in your browser.

---

## Verification & Testing Commands

```powershell
# Backend API & forensics test suite (18 tests against PostgreSQL)
backend\.venv\Scripts\pytest.exe -v

# Frontend unit/component tests (Vitest + React Testing Library)
npm --prefix frontend test

# Frontend TypeScript check & optimized production bundle
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

---

## Documentation Index

- [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) — End-to-end system design & 13-table PostgreSQL schema
- [`docs/DEMO_GUIDE.md`](./docs/DEMO_GUIDE.md) — Step-by-step live demo walkthrough & 5–7 minute hackathon narration script
- [`docs/API_OVERVIEW.md`](./docs/API_OVERVIEW.md) — Complete FastAPI endpoint reference
- [`docs/SECURITY_AND_INTEGRITY.md`](./docs/SECURITY_AND_INTEGRITY.md) — SHA-256 vaulting, prompt-injection defense & epistemic safeguards
- [`docs/KNOWN_LIMITATIONS.md`](./docs/KNOWN_LIMITATIONS.md) — Optional Tesseract OCR, Ollama fallback & investigative lead boundaries
- [`sample_data/CYRUS-DEMO-001/README.md`](./sample_data/CYRUS-DEMO-001/README.md) — Synthetic financial fraud & CDR case bundle documentation
