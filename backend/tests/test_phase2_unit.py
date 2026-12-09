"""Phase 2 unit tests for parsers, entity extraction, canonicalization, and timeline."""

from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from app.services.nlp.canonicalizer import canonicalize_entity
from app.services.nlp.entity_extractor import extract_entities_from_chunk
from app.services.nlp.timeline_builder import extract_timeline_from_chunk, parse_timestamp_preserving_tz
from app.services.parsers import EvidenceParseError
from app.services.parsers.dispatcher import parse_evidence_file


def test_pdf_parser_extracts_text_and_metadata(tmp_path: Path):
    pdf_path = tmp_path / "fir.pdf"
    doc = pymupdf.open()
    doc.set_metadata({"title": "Synthetic FIR 101", "author": "Insp. A. Sharma", "creationDate": "D:20261101101500+05'30'"})
    page = doc.new_page()
    page.insert_text((72, 72), "Suspect Rahul Sharma called +91-9876543210 from Noida on 2026-11-01 10:15:00 IST.")
    doc.save(str(pdf_path))
    doc.close()

    outcome = parse_evidence_file(pdf_path, ".pdf")
    assert outcome.metadata["page_count"] == 1
    assert outcome.metadata["author"] == "Insp. A. Sharma"
    page_chunks = [c for c in outcome.chunks if c.artifact_type == "PDF_PAGE"]
    assert len(page_chunks) == 1
    assert "Rahul Sharma" in page_chunks[0].raw_text


def test_corrupted_and_unsupported_files_handled_gracefully(tmp_path: Path):
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\nnot_a_valid_pdf_body")
    with pytest.raises(EvidenceParseError):
        parse_evidence_file(bad_pdf, ".pdf")

    bad_img = tmp_path / "corrupt.png"
    bad_img.write_bytes(b"\x89PNG\r\n\x1a\nbad_image_payload")
    with pytest.raises(EvidenceParseError):
        parse_evidence_file(bad_img, ".png")

    empty_txt = tmp_path / "empty.txt"
    empty_txt.write_bytes(b"")
    with pytest.raises(EvidenceParseError):
        parse_evidence_file(empty_txt, ".txt")

    unsupported = tmp_path / "archive.xyz"
    unsupported.write_bytes(b"data")
    with pytest.raises(EvidenceParseError):
        parse_evidence_file(unsupported, ".xyz")


def test_image_exif_and_optional_ocr_fallback(tmp_path: Path):
    img_path = tmp_path / "capture.jpg"
    img = Image.new("RGB", (64, 64), color=(10, 20, 30))
    exif = Image.Exif()
    exif[0x010F] = "Canon"
    exif[0x0110] = "EOS Test"
    exif[0x0132] = "2026:11:02 14:22:10"
    img.save(str(img_path), format="JPEG", exif=exif)

    outcome = parse_evidence_file(img_path, ".jpg")
    assert outcome.metadata["Make"] == "Canon"
    assert outcome.metadata["DateTime"] == "2026:11:02 14:22:10"
    assert outcome.metadata["ocr_status"] in {"UNAVAILABLE", "COMPLETED"}
    exif_chunks = [c for c in outcome.chunks if c.artifact_type == "IMAGE_EXIF"]
    assert len(exif_chunks) == 1


def test_entity_canonicalization_and_no_fuzzy_person_merge():
    # Phone normalization across formats
    p1 = canonicalize_entity("PHONE", "+91-98765-43210")
    p2 = canonicalize_entity("PHONE", "09876543210")
    p3 = canonicalize_entity("PHONE", "9876543210")
    assert p1.canonical_value == p2.canonical_value == p3.canonical_value == "+919876543210"

    # Email normalization
    e1 = canonicalize_entity("EMAIL", "Rahul.Sharma@Example.COM")
    e2 = canonicalize_entity("EMAIL", "rahul.sharma@example.com")
    assert e1.canonical_value == e2.canonical_value == "rahul.sharma@example.com"

    # Person: honorific stripping merges exact same full name, NEVER similar names
    n_mr = canonicalize_entity("PERSON", "Mr. Rahul Sharma")
    n_plain = canonicalize_entity("PERSON", "Rahul Sharma")
    n_verma = canonicalize_entity("PERSON", "Rahul Verma")
    n_initial = canonicalize_entity("PERSON", "R. Sharma")
    assert n_mr.canonical_value == n_plain.canonical_value == "rahul sharma"
    assert n_verma.canonical_value != n_plain.canonical_value
    assert n_initial.canonical_value != n_plain.canonical_value


def test_timeline_timezone_and_ambiguous_dates():
    dt_ist, prec, ambig, has_time, tz = parse_timestamp_preserving_tz("2026-11-01 16:45:00 IST")
    assert dt_ist is not None
    assert prec == "EXACT_SECOND"
    assert ambig is False
    assert has_time is True
    assert tz == "IST"

    # Partial month/year must NOT invent a day
    dt_month, prec_m, ambig_m, _, _ = parse_timestamp_preserving_tz("November 2026")
    assert dt_month is None
    assert prec_m == "MONTH"
    assert ambig_m is True

    # Day/month without year must NOT invent a year
    dt_no_yr, prec_ny, ambig_ny, _, _ = parse_timestamp_preserving_tz("14/11")
    assert dt_no_yr is None
    assert prec_ny == "AMBIGUOUS"
    assert ambig_ny is True

    # Numeric 04/05/2026 is flagged ambiguous (day vs month order)
    dt_slash, _, ambig_slash, has_time_s, _ = parse_timestamp_preserving_tz("04/05/2026")
    assert dt_slash is not None
    assert ambig_slash is True
    assert has_time_s is False
