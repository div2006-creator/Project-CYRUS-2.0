# CYRUS 2.0 — Known Limitations & Scope Boundaries

CYRUS 2.0 prioritizes **forensic integrity, deterministic repeatability, and transparency**. The following technical and operational limitations apply to the current release:

1. **Image OCR Availability (Optional Tesseract):**
   - `pytesseract` + `Pillow` integration is implemented in `backend/app/services/parsers/image_parser.py`.
   - When the host system lacks the external `tesseract` binary (verified absent on the Windows verification host), CYRUS 2.0 skips OCR cleanly, logs a warning on the processing run, and still completes Pillow EXIF/GPS metadata extraction without crashing.
2. **Scanned Image-Only PDFs:**
   - `pdf_parser.py` uses `PyMuPDF` (`pymupdf`) to extract embedded text layers and page structure. Purely raster/scanned PDFs without an embedded text layer record a parser warning instead of OCR text unless OCR tooling is configured.
3. **NER Coverage on Transliterated Names & Domain Slang:**
   - `entity_extractor.py` combines deterministic regex patterns (`PHONE_IN_RE`, `EMAIL_RE`, `IFSC_RE`, `UPI_RE`, `BANK_ACCOUNT_CTX_RE`, `TXN_ID_RE`, `PAN_RE`) with `spaCy` `en_core_web_sm`. Uncommon or transliterated South Asian personal names in free-form prose may occasionally be missed or need structured CSV/JSON column headers for full recall.
4. **Local LLM Enrichment Optionality (Ollama):**
   - `ollama_client.py` connects to `OLLAMA_BASE_URL` (`http://localhost:11434`) using `OLLAMA_MODEL` (`qwen2.5:7b-instruct`). When Ollama is offline, unreachable, or lacks the target model, `investigator.py` automatically runs in `DETERMINISTIC_FALLBACK` mode.
5. **Deterministic Thresholds Are Leads, Not Legal Proof:**
   - Thresholds in `AnomalyThresholds` (`min_comm_frequency=4`, `burst_window_minutes=30`, `min_burst_interactions=3`, `off_hours_start=0..5`, `min_repeated_transfers=3`, `amount_zscore_threshold=1.9`, `timeline_gap_hours=72.0`) flag investigative leads that require human verification against original documents and KYC records.
6. **Legacy C++ Firewall Snapshot:**
   - Original CYRUS 1.0 C++ files are preserved unmodified in `legacy_cpp_scanner/` and `Project-Cyrus-New-main/` for historical reference; they are not compiled or executed as part of the CYRUS 2.0 runtime.
7. **Single-Investigator Local Deployment Scope:**
   - Designed as a local/hackathon single-investigator workstation (`PostgreSQL 16` + `FastAPI` + `Vite React`). Multi-tenant RBAC, S3 object-lock storage, and distributed job queues are outside Phase 5 scope.
