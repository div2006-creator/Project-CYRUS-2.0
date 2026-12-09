"""Image metadata/EXIF extractor with optional Tesseract OCR fallback."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import ExifTags, Image, UnidentifiedImageError

from app.services.parsers import EvidenceParseError, ParseOutcome, ParsedArtifactChunk

# Map EXIF tag IDs to human-readable names
_TAG_NAMES: Dict[int, str] = ExifTags.TAGS
_GPS_TAG_NAMES: Dict[int, str] = ExifTags.GPSTAGS


def _rational_to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        if isinstance(value, tuple) and len(value) == 2 and value[1]:
            return float(value[0]) / float(value[1])
        raise


def _dms_to_decimal(dms: Any, ref: str) -> Optional[float]:
    try:
        deg = _rational_to_float(dms[0])
        minutes = _rational_to_float(dms[1])
        seconds = _rational_to_float(dms[2])
        decimal = deg + (minutes / 60.0) + (seconds / 3600.0)
        if ref in ("S", "W"):
            decimal = -decimal
        return round(decimal, 6)
    except Exception:
        return None


def _extract_exif_metadata(img: Image.Image) -> Dict[str, Any]:
    exif_summary: Dict[str, Any] = {
        "image_format": img.format,
        "image_mode": img.mode,
        "width": img.width,
        "height": img.height,
    }

    exif_data = img.getexif()
    if not exif_data:
        return exif_summary

    for tag_id, raw_val in exif_data.items():
        tag_name = _TAG_NAMES.get(tag_id, str(tag_id))
        if tag_name in {
            "Make",
            "Model",
            "Software",
            "DateTime",
            "DateTimeOriginal",
            "DateTimeDigitized",
            "Artist",
            "ImageDescription",
        }:
            cleaned = str(raw_val).replace("\x00", "").strip()
            if cleaned:
                exif_summary[tag_name] = cleaned

    # Sub-IFDs (ExifOffset 0x8769 and GPSInfo 0x8825)
    for ifd_id in (0x8769,):
        try:
            sub_ifd = exif_data.get_ifd(ifd_id)
            for tag_id, raw_val in sub_ifd.items():
                tag_name = _TAG_NAMES.get(tag_id, str(tag_id))
                if tag_name in {"DateTimeOriginal", "DateTimeDigitized", "LensModel"}:
                    cleaned = str(raw_val).replace("\x00", "").strip()
                    if cleaned:
                        exif_summary[tag_name] = cleaned
        except Exception:
            pass

    try:
        gps_ifd = exif_data.get_ifd(0x8825)
        if gps_ifd:
            gps_named = {_GPS_TAG_NAMES.get(k, str(k)): v for k, v in gps_ifd.items()}
            lat = _dms_to_decimal(
                gps_named.get("GPSLatitude"), str(gps_named.get("GPSLatitudeRef", "N"))
            )
            lon = _dms_to_decimal(
                gps_named.get("GPSLongitude"), str(gps_named.get("GPSLongitudeRef", "E"))
            )
            if lat is not None and lon is not None:
                exif_summary["gps_latitude"] = lat
                exif_summary["gps_longitude"] = lon
    except Exception:
        pass

    return exif_summary


def _try_optional_tesseract_ocr(img: Image.Image) -> Tuple[str, Optional[str], Optional[str]]:
    """Run Tesseract OCR if installed; gracefully return unavailable status otherwise."""
    try:
        import pytesseract
    except ImportError:
        return "UNAVAILABLE", None, "pytesseract package is not installed; OCR skipped."

    try:
        ocr_text = pytesseract.image_to_string(img)
        cleaned = (ocr_text or "").strip()
        return "COMPLETED", cleaned, None
    except pytesseract.TesseractNotFoundError:
        return (
            "UNAVAILABLE",
            None,
            "Tesseract binary is not installed on host; continued with EXIF metadata only.",
        )
    except Exception as exc:
        return "FAILED", None, f"OCR execution failed gracefully: {exc}"


def parse_image(file_path: Path) -> ParseOutcome:
    """Verify image integrity, extract EXIF/GPS metadata, and optionally run Tesseract OCR."""
    try:
        with Image.open(file_path) as probe:
            probe.verify()
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise EvidenceParseError(f"Corrupted or unreadable image file: {exc}") from exc

    chunks: List[ParsedArtifactChunk] = []
    warnings: List[str] = []

    with Image.open(file_path) as img:
        exif_meta = _extract_exif_metadata(img)
        exif_lines = [f"{k}: {v}" for k, v in exif_meta.items()]
        exif_text = "\n".join(exif_lines)
        chunks.append(
            ParsedArtifactChunk(
                artifact_type="IMAGE_EXIF",
                page_or_row_ref="exif",
                raw_text=exif_text,
                structured_data=exif_meta,
                char_offset_start=0,
                char_offset_end=len(exif_text),
            )
        )

        ocr_status, ocr_text, ocr_note = _try_optional_tesseract_ocr(img)
        exif_meta["ocr_status"] = ocr_status
        if ocr_note:
            exif_meta["ocr_note"] = ocr_note
            warnings.append(ocr_note)

        if ocr_status == "COMPLETED" and ocr_text:
            chunks.append(
                ParsedArtifactChunk(
                    artifact_type="IMAGE_OCR",
                    page_or_row_ref="ocr",
                    raw_text=ocr_text,
                    structured_data={"ocr_engine": "tesseract", "char_count": len(ocr_text)},
                    char_offset_start=0,
                    char_offset_end=len(ocr_text),
                )
            )
        elif ocr_status == "COMPLETED":
            warnings.append("Tesseract OCR completed cleanly with 0 detected text characters.")

    return ParseOutcome(chunks=chunks, metadata=exif_meta, warnings=warnings)
