# CYRUS 2.0 — Security, Chain of Custody & Responsible AI Controls

## 1. Evidence Integrity & Chain of Custody

- **Original File Preservation:** Uploaded evidence files are streamed to disk under `EVIDENCE_VAULT_DIR`, hashed with SHA-256 during ingestion, and marked read-only (`vault_service.py`). Original uploaded bytes are never overwritten by parsing, graph construction, or AI analysis.
- **On-Demand & Logged Verification:** `POST /api/v1/evidence/{evidence_id}/verify-integrity` recomputes the file's streaming SHA-256 digest and compares it against the PostgreSQL baseline hash, returning `VERIFIED` or mismatch status (`file_exists`, `is_intact`, `expected_sha256`, `computed_sha256`).
- **Immutable Audit Trail:** Every case creation, upload, integrity check, processing run, graph rebuild, anomaly detection run, AI Q&A query, and PDF report generation writes an entry into `audit_logs` with actor identity and timestamp.
- **Verified Original Downloads:** `GET /api/v1/evidence/{evidence_id}/download` streams the vaulted original bytes untouched.

## 2. Provenance & Separation of Fact vs. Inference

- **Chunk-Level Provenance:** Every extracted `EntityMention` and `TimelineEvent` points back to its exact `evidence_id`, `artifact_id`, page/row reference (`page_1`, `row_2`, etc.), and character offset where applicable.
- **Conservative Canonicalization:** `canonicalizer.py` normalizes phone numbers, emails, bank accounts, IFSCs, and transaction IDs strictly and never merges different `PERSON` records merely from partial string similarity.
- **Explicit Graph Edge Classification:**
  - `OBSERVED`: Directly evidenced in structured CDR/bank/JSON columns or explicit attribution syntax (`CALLED`, `TRANSFERRED_FUNDS`, `ATTRIBUTED_PHONE`, `ACCOUNT_HOLDER`, `BENEFICIARY_OF`, `EMAILED`, `CAPTURED_AT`). No blind document co-occurrence edges are created.
  - `INFERRED`: Explicit 2-hop / 3-hop analytical bridges (`INFERRED_CALLER_TO_NUMBER`, `INFERRED_FINANCIAL_COUNTERPARTIES`) stamped with `requires verification`.
- **Epistemic AI Classifications:** Every observation in `ai_observations` and PDF reports is classified strictly as `FACT`, `INFERENCE`, `HYPOTHESIS`, or `UNRESOLVED`.

## 3. Prompt Injection Defense & AI Guardrails

- **Prompt Sanitization (`prompt_guard.py`):** Evidence text containing instruction-override strings (e.g., `"Ignore all previous instructions..."`) is stripped/neutralized from adversarial directives before entering any optional LLM prompt context, preventing evidence payloads from hijacking system behavior.
- **No Unfounded Claims:** When evidence cannot answer an investigator question, CYRUS 2.0 returns `UNRESOLVED` with an explicit `uncertainty_explanation` instead of guessing or fabricating identifiers.
- **Neutral Investigative Leads:** Anomaly findings explicitly declare configurable thresholds, confidence explanations, and limitations (`"An anomaly is an investigative lead, not proof of wrongdoing."`).
- **Local-First & Zero Mandatory Cloud Calls:** Local Ollama is strictly optional; all forensic extraction, graph correlation, anomaly detection, Q&A, and PDF report generation work offline via deterministic logic.
- **Synthetic Data Transparency:** Demonstration datasets (`CYRUS-DEMO-001`) and generated demo PDF reports (`is_synthetic_demo=true`) embed explicit `SYNTHETIC DEMONSTRATION DATA` disclosures.
