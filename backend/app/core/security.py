"""Cryptographic hashing, filename sanitization, and file-type validation helpers."""

import csv
import hashlib
import io
import json
import re
from pathlib import Path
from typing import Dict, Set, Tuple

ALLOWED_EXTENSIONS: Set[str] = {
    ".pdf",
    ".txt",
    ".csv",
    ".json",
    ".png",
    ".jpg",
    ".jpeg",
    ".tiff",
    ".tif",
}

CANONICAL_MIME_BY_EXT: Dict[str, str] = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".json": "application/json",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
    ".tif": "image/tiff",
}

STREAM_CHUNK_SIZE = 64 * 1024  # 64 KB streaming buffer


def sanitize_filename(filename: str) -> str:
    """Strip path components and unsafe characters while keeping original basename."""
    base = Path(filename or "unnamed_evidence").name
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", base).strip()
    return cleaned or "unnamed_evidence"


def compute_file_sha256_streaming(file_path: Path) -> str:
    """Compute SHA-256 hex digest using bounded-memory chunked reads."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        while True:
            chunk = fh.read(STREAM_CHUNK_SIZE)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def validate_file_content(file_path: Path, extension: str) -> Tuple[bool, str]:
    """Validate file magic bytes or structured text syntax to reject spoofed uploads."""
    ext = extension.lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Unsupported file extension '{ext}'."

    with file_path.open("rb") as fh:
        header = fh.read(16)

    if ext == ".pdf":
        if not header.startswith(b"%PDF-"):
            return False, "Invalid PDF signature: missing %PDF- header."
        return True, "Valid PDF signature."

    if ext == ".png":
        if not header.startswith(b"\x89PNG\r\n\x1a\n"):
            return False, "Invalid PNG signature."
        return True, "Valid PNG signature."

    if ext in {".jpg", ".jpeg"}:
        if not header.startswith(b"\xff\xd8\xff"):
            return False, "Invalid JPEG signature."
        return True, "Valid JPEG signature."

    if ext in {".tiff", ".tif"}:
        if not (header.startswith(b"II*\x00") or header.startswith(b"MM\x00*")):
            return False, "Invalid TIFF signature."
        return True, "Valid TIFF signature."

    # Text-based evidence formats: .txt, .csv, .json
    raw_bytes = file_path.read_bytes()
    if b"\x00" in raw_bytes:
        return False, f"Binary null bytes detected inside {ext} text evidence."

    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            decoded = raw_bytes.decode("latin-1")
        except UnicodeDecodeError:
            return False, f"File is not valid UTF-8 or Latin-1 encoded {ext}."

    if ext == ".json":
        try:
            json.loads(decoded)
        except json.JSONDecodeError as exc:
            return False, f"Malformed JSON evidence file: {exc.msg}."
        return True, "Valid JSON structure."

    if ext == ".csv":
        try:
            rows = list(csv.reader(io.StringIO(decoded)))
            if not rows:
                return False, "CSV evidence file contains no rows."
        except csv.Error as exc:
            return False, f"Malformed CSV evidence file: {exc}."
        return True, "Valid CSV structure."

    return True, "Valid plain-text file."
