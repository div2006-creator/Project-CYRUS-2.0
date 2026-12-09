# CYRUS 2.0 — REST API Overview

Base URL: `http://127.0.0.1:8000`
Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`

## Health

- `GET /health` — Verifies FastAPI readiness and live PostgreSQL connectivity (`database: "connected"`).

## Case Management (`/api/v1/cases`)

- `POST /api/v1/cases` — Create a new investigation case (`CaseCreate` -> `CaseSummaryResponse`).
- `GET /api/v1/cases` — List cases with live evidence and verified counts (`limit`, `offset`).
- `GET /api/v1/cases/{case_id}` — Retrieve detailed case metadata and total vaulted bytes (`CaseDetailResponse`).

## Evidence Vault (`/api/v1`)

- `POST /api/v1/cases/{case_id}/evidence` — Multipart upload (`file`, `uploaded_by`, `notes`); computes streaming SHA-256 and stores read-only in vault.
- `GET /api/v1/cases/{case_id}/evidence` — List all evidence items in a case.
- `GET /api/v1/evidence/{evidence_id}` — Retrieve full metadata, SHA-256 hash, and processing run history.
- `GET /api/v1/evidence/{evidence_id}/history` — List processing history runs.
- `POST /api/v1/evidence/{evidence_id}/verify-integrity` — Recompute live SHA-256 on vaulted bytes and log verification result.
- `GET /api/v1/evidence/{evidence_id}/download` — Stream original untouched evidence file.

## Parsing, Entities & Timeline (`/api/v1`)

- `POST /api/v1/evidence/{evidence_id}/process` — Parse single evidence item, extract entities/mentions, canonicalize, and build timeline events.
- `POST /api/v1/cases/{case_id}/process-all` — Batch process all case evidence items.
- `GET /api/v1/evidence/{evidence_id}/artifacts` — View parsed text chunks and structured JSON rows.
- `GET /api/v1/cases/{case_id}/entities` — List/filter canonical entities (`entity_type`, `q`).
- `GET /api/v1/entities/{entity_id}` — Inspect entity details and exact source mentions.
- `GET /api/v1/cases/{case_id}/timeline` — Retrieve chronological events (`include_ambiguous`, `event_type`).

## Relationship Graph (`/api/v1`)

- `POST /api/v1/cases/{case_id}/graph/build` — Compute evidence-backed `OBSERVED` and analytical `INFERRED` relationships.
- `GET /api/v1/cases/{case_id}/graph` — Fetch graph nodes, edges, centrality metrics, and connected component summary.
- `GET /api/v1/cases/{case_id}/relationships` — Filter persisted relationships.
- `GET /api/v1/relationships/{relationship_id}` — Inspect supporting context for a single edge.
- `GET /api/v1/cases/{case_id}/paths` — Compute NetworkX shortest path between two canonical entities (`source_entity_id`, `target_entity_id`, `directed`, `include_inferred`).

## Anomaly Detection (`/api/v1`)

- `POST /api/v1/cases/{case_id}/analyze-anomalies` — Execute deterministic rules with default or custom `AnomalyThresholdsRequest`.
- `GET /api/v1/cases/{case_id}/anomalies` — List detected leads (`category`, `severity`).
- `GET /api/v1/anomalies/{anomaly_id}` — Inspect rule thresholds, confidence explanation, and limitations.

## Hybrid AI Investigation (`/api/v1`)

- `GET /api/v1/ai/ollama-status` — Inspect local Ollama readiness and fallback state.
- `POST /api/v1/cases/{case_id}/investigate` — Generate structured `FACT` / `INFERENCE` / `HYPOTHESIS` / `UNRESOLVED` observations.
- `POST /api/v1/cases/{case_id}/ask` — Answer natural-language investigator questions strictly from extracted evidence (returns `UNRESOLVED` if unsupported).
- `GET /api/v1/cases/{case_id}/observations` — List persisted investigation observations (`classification`).

## Forensic Reports & Audit Trail (`/api/v1`)

- `POST /api/v1/cases/{case_id}/reports` — Generate a ReportLab PDF compilation (`is_synthetic_demo`, `title`, `generated_by`).
- `GET /api/v1/cases/{case_id}/reports` — List generated reports with PDF SHA-256 digests.
- `GET /api/v1/reports/{report_id}/download` — Download generated forensic PDF.
- `GET /api/v1/audit-logs` & `GET /api/v1/cases/{case_id}/audit-logs` — Inspect chronological chain-of-custody logs.
