# CYRUS 2.0 — System Architecture

**CYRUS 2.0 (Cyber Intelligence & Unified Evidence Analysis System)** is an AI-powered digital forensics and investigative intelligence platform built for the **Surakshit Bharat Innovation Challenge** (BPR&D / CDTI Ghaziabad / Ministry of Home Affairs, Government of India).

## High-Level Architecture

```
+-------------------------------------------------------------------------+
| React 18 + TypeScript + Vite Frontend (frontend/, port 5173)            |
|  - Route-split Workspace (Overview, Investigations, Evidence Vault,     |
|    Entities, Cytoscape Graph, Timeline, Anomalies, AI Investigation,    |
|    Forensic Reports, Audit Logs, Settings)                              |
|  - Axios REST client + TanStack Query v5 + Recharts + Cytoscape.js      |
+------------------------------------+------------------------------------+
                                     | REST JSON / Multipart / PDF Stream
                                     | /api/v1/* & /health
+------------------------------------v------------------------------------+
| FastAPI + Pydantic v2 Backend (backend/app/, port 8000)                 |
|  - Phase 1: Case Mgmt, Immutable Vault (SHA-256 + read-only), Audit     |
|  - Phase 2: Parsers (PyMuPDF, CSV/JSON/TXT, Pillow EXIF + opt OCR),     |
|             spaCy + Regex NER, Canonicalizer, Timeline Builder          |
|  - Phase 3: NetworkX Relationship Graph (OBSERVED vs INFERRED),         |
|             Deterministic Anomaly Engine, Hybrid AI Investigator        |
|             (Deterministic Fallback + Optional Ollama + Prompt Guard),  |
|             ReportLab Forensic PDF Generator                            |
+------------------+---------------------------------+--------------------+
                   |                                 |
+------------------v------------------+ +------------v--------------------+
| PostgreSQL 16 (Docker Compose)      | | Local File Vault (Immutable)    |
|  - 13 Alembic-migrated tables       | |  - storage/evidence_vault/      |
|  - Host port 5433 -> container 5432 | |  - storage/reports/             |
+-------------------------------------+ +---------------------------------+
```

## Repository Structure

- `backend/app/api/routes/` — FastAPI routers (`cases.py`, `evidence.py`, `intelligence.py`, `graph.py`, `anomalies.py`, `investigation.py`, `reports.py`, `audit.py`).
- `backend/app/db/models.py` — SQLAlchemy 2.0 ORM definitions and `alembic/` migrations (`0001`–`0003`).
- `backend/app/services/vault_service.py` — Streaming SHA-256 hashing, read-only file locking, and integrity verification.
- `backend/app/services/parsers/` — Modular evidence parsers (`pdf_parser.py`, `csv_json_parser.py`, `text_parser.py`, `image_parser.py`, `dispatcher.py`).
- `backend/app/services/nlp/` — Hybrid `spaCy` + deterministic regex entity extraction (`entity_extractor.py`), conservative canonicalizer (`canonicalizer.py`), and timezone-preserving timeline builder (`timeline_builder.py`).
- `backend/app/services/graph/` — Evidence-backed relationship builder (`relationship_builder.py`) and NetworkX graph metrics/shortest-path analyzer (`network_analyzer.py`).
- `backend/app/services/analysis/anomaly_detector.py` — Explainable, threshold-configurable deterministic anomaly detector.
- `backend/app/services/ai/` — Prompt-injection sanitizer (`prompt_guard.py`), optional Ollama client (`ollama_client.py`), and deterministic-first investigator (`investigator.py`).
- `backend/app/services/report_service.py` — ReportLab PDF compiler with SHA-256 digests and epistemic sectioning (`FACT`, `INFERENCE`, `HYPOTHESIS`, `UNRESOLVED`).
- `frontend/src/` — Route-split React 18 TypeScript SPA (`pages/`, `components/`, `services/`, `hooks/`, `utils/`, `test/`).
- `sample_data/CYRUS-DEMO-001/` — Fictional synthetic investigation bundle + deterministic generator (`generate_demo_case.py`) and idempotent API seeder (`seed_demo_case.py`).
- `legacy_cpp_scanner/` — Preserved original CYRUS 1.0 C++ LLM Security Firewall artifacts (untouched reference legacy code).

## PostgreSQL Schema Overview (13 Tables)

1. `alembic_version`
2. `cases`
3. `evidence_items`
4. `evidence_processing_runs`
5. `extracted_artifacts`
6. `entities`
7. `entity_mentions`
8. `timeline_events`
9. `relationships`
10. `anomaly_findings`
11. `ai_observations`
12. `investigation_reports`
13. `audit_logs`
