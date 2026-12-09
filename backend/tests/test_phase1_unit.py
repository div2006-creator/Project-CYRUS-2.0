"""Phase 1 unit tests for configuration, streaming SHA-256, and file validation."""

import hashlib
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import (
    compute_file_sha256_streaming,
    sanitize_filename,
    validate_file_content,
)


def test_settings_enforces_postgresql_url():
    with pytest.raises(ValidationError):
        Settings(DATABASE_URL="sqlite:///./local.db")


def test_sanitize_filename_strips_traversal():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("C:\\temp\\bad<name>.pdf") == "bad_name_.pdf"


def test_streaming_sha256_matches_hashlib(tmp_path: Path):
    payload = b"CYRUS-2.0-FORENSIC-BLOCK-" * 5000  # >120 KB to span multiple 64 KB chunks
    sample = tmp_path / "large_evidence.txt"
    sample.write_bytes(payload)

    assert compute_file_sha256_streaming(sample) == hashlib.sha256(payload).hexdigest()


def test_magic_byte_and_syntax_validation(tmp_path: Path):
    pdf_ok = tmp_path / "ok.pdf"
    pdf_ok.write_bytes(b"%PDF-1.7\n...")
    assert validate_file_content(pdf_ok, ".pdf")[0] is True

    pdf_spoof = tmp_path / "spoof.pdf"
    pdf_spoof.write_bytes(b"PLAIN TEXT SPOOF")
    assert validate_file_content(pdf_spoof, ".pdf")[0] is False

    png_ok = tmp_path / "ok.png"
    png_ok.write_bytes(b"\x89PNG\r\n\x1a\nrest")
    assert validate_file_content(png_ok, ".png")[0] is True

    json_bad = tmp_path / "bad.json"
    json_bad.write_text("{invalid json", encoding="utf-8")
    assert validate_file_content(json_bad, ".json")[0] is False

    csv_ok = tmp_path / "ok.csv"
    csv_ok.write_text("col1,col2\nval1,val2\n", encoding="utf-8")
    assert validate_file_content(csv_ok, ".csv")[0] is True

    txt_bin = tmp_path / "bin.txt"
    txt_bin.write_bytes(b"abc\x00def")
    assert validate_file_content(txt_bin, ".txt")[0] is False
