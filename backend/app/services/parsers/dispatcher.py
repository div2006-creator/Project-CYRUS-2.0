"""Format dispatcher routing immutable vaulted evidence files to the right parser."""

from pathlib import Path

from app.services.parsers import EvidenceParseError, ParseOutcome
from app.services.parsers.csv_json_parser import parse_csv, parse_json
from app.services.parsers.image_parser import parse_image
from app.services.parsers.pdf_parser import parse_pdf
from app.services.parsers.text_parser import parse_txt


def parse_evidence_file(file_path: Path, extension: str) -> ParseOutcome:
    """Dispatch read-only parsing by validated extension."""
    if not file_path.is_file():
        raise EvidenceParseError(f"Vaulted evidence file missing on disk: {file_path}")

    ext = extension.lower()
    if ext == ".pdf":
        return parse_pdf(file_path)
    if ext == ".csv":
        return parse_csv(file_path)
    if ext == ".json":
        return parse_json(file_path)
    if ext == ".txt":
        return parse_txt(file_path)
    if ext in {".png", ".jpg", ".jpeg", ".tiff", ".tif"}:
        return parse_image(file_path)

    raise EvidenceParseError(f"Unsupported evidence format '{ext}'.")
