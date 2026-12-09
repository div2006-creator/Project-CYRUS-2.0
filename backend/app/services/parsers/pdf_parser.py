"""PDF text and metadata extractor powered by PyMuPDF (fitz)."""

from pathlib import Path
from typing import Any, Dict, List

import pymupdf

from app.services.parsers import EvidenceParseError, ParseOutcome, ParsedArtifactChunk


def parse_pdf(file_path: Path) -> ParseOutcome:
    """Extract per-page text with character offsets and PDF metadata without altering source."""
    try:
        doc = pymupdf.open(str(file_path))
    except Exception as exc:
        raise EvidenceParseError(f"Failed to open PDF file: {exc}") from exc

    try:
        if doc.is_encrypted and not doc.authenticate(""):
            raise EvidenceParseError("PDF is password-protected/encrypted and cannot be extracted.")

        if doc.page_count == 0:
            raise EvidenceParseError("PDF contains 0 pages.")

        raw_meta = doc.metadata or {}
        clean_meta: Dict[str, Any] = {
            k: v for k, v in raw_meta.items() if v is not None and str(v).strip() != ""
        }
        clean_meta["page_count"] = doc.page_count

        chunks: List[ParsedArtifactChunk] = []
        warnings: List[str] = []

        if clean_meta:
            meta_lines = [f"{k}: {v}" for k, v in clean_meta.items()]
            chunks.append(
                ParsedArtifactChunk(
                    artifact_type="FILE_METADATA",
                    page_or_row_ref="pdf_metadata",
                    raw_text="\n".join(meta_lines),
                    structured_data=clean_meta,
                    char_offset_start=0,
                    char_offset_end=len("\n".join(meta_lines)),
                )
            )

        running_offset = 0
        non_empty_pages = 0
        for idx in range(doc.page_count):
            page_num = idx + 1
            page = doc.load_page(idx)
            page_text = (page.get_text("text") or "").strip()
            start_off = running_offset
            end_off = start_off + len(page_text)
            running_offset = end_off + 1

            if page_text:
                non_empty_pages += 1

            chunks.append(
                ParsedArtifactChunk(
                    artifact_type="PDF_PAGE",
                    page_or_row_ref=f"page:{page_num}",
                    raw_text=page_text,
                    structured_data={"page_number": page_num, "char_count": len(page_text)},
                    char_offset_start=start_off,
                    char_offset_end=end_off,
                )
            )

        if non_empty_pages == 0:
            warnings.append(
                "PDF contains no selectable text across pages (may be a scanned image PDF)."
            )

        return ParseOutcome(chunks=chunks, metadata=clean_meta, warnings=warnings)
    finally:
        doc.close()
