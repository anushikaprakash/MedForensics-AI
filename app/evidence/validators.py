"""Validation rules for safe Phase 4 evidence files."""

import codecs
from pathlib import Path

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename


TEXT_EXTENSIONS = {".csv", ".json", ".txt", ".log"}
BINARY_EXTENSIONS = {".pcap", ".pcapng", ".cap", ".raw", ".mem", ".vmem", ".dmp", ".lime", ".img", ".dd", ".e01", ".001", ".vhd", ".vhdx", ".vmdk", ".png", ".jpg", ".jpeg", ".pdf", ".zip"}
ALLOWED_EXTENSIONS = TEXT_EXTENSIONS | BINARY_EXTENSIONS
ALLOWED_MIME_TYPES = {
    ".csv": {"text/csv", "application/csv", "text/plain", "application/vnd.ms-excel"},
    ".json": {"application/json", "text/json", "text/plain"},
    ".txt": {"text/plain"},
    ".log": {"text/plain", "application/octet-stream"},
    **{extension: {"application/octet-stream", "application/x-pcap", "application/vnd.tcpdump.pcap",
                   "image/png", "image/jpeg", "application/pdf", "application/zip",
                   "application/x-raw-disk-image"} for extension in BINARY_EXTENSIONS},
}


class EvidenceValidationError(ValueError):
    """A user-correctable evidence validation failure."""


def validate_upload(file: FileStorage, maximum_size: int) -> dict:
    """Validate filename, extension, MIME type, byte content, and size."""
    raw_filename = (file.filename or "").strip()
    if not raw_filename:
        raise EvidenceValidationError("Select an evidence file to upload.")
    if Path(raw_filename).is_absolute() or Path(raw_filename).name != raw_filename:
        raise EvidenceValidationError("The evidence filename contains an unsafe path.")

    original_filename = secure_filename(raw_filename)
    if not original_filename:
        raise EvidenceValidationError("The evidence filename is invalid.")

    extension = Path(original_filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise EvidenceValidationError("Only CSV, JSON, TXT, and LOG files are allowed. Phase 3 additionally accepts explicitly approved forensic binary formats.")

    mime_type = (file.mimetype or "application/octet-stream").lower()
    if mime_type not in ALLOWED_MIME_TYPES[extension]:
        raise EvidenceValidationError(
            f"The reported content type '{mime_type}' is not valid for {extension} evidence."
        )

    stream = file.stream
    stream.seek(0, 2)
    file_size = stream.tell()
    stream.seek(0)
    if file_size == 0:
        raise EvidenceValidationError("Empty evidence files are not allowed.")
    if file_size > maximum_size:
        raise EvidenceValidationError("The evidence file exceeds the 10 MB limit.")

    if extension in BINARY_EXTENSIONS:
        header = stream.read(16)
        stream.seek(0)
        signatures = {
            ".pcap": (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d"),
            ".pcapng": (b"\x0a\x0d\x0d\x0a",), ".png": (b"\x89PNG\r\n\x1a\n",),
            ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
            ".pdf": (b"%PDF-",), ".zip": (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"),
        }
        expected = signatures.get(extension)
        if expected and not any(header.startswith(value) for value in expected):
            raise EvidenceValidationError(f"The file signature is not valid for {extension} evidence.")
        return {
            "original_filename": original_filename, "file_extension": extension,
            "mime_type": mime_type, "file_size": file_size,
        }

    decoder = codecs.getincrementaldecoder("utf-8")("strict")
    try:
        for chunk in iter(lambda: stream.read(8192), b""):
            if b"\x00" in chunk:
                raise EvidenceValidationError("Binary content is not allowed for this evidence type.")
            decoder.decode(chunk, final=False)
        decoder.decode(b"", final=True)
    except UnicodeDecodeError as error:
        raise EvidenceValidationError("Evidence text must use UTF-8 encoding.") from error
    finally:
        stream.seek(0)

    return {
        "original_filename": original_filename,
        "file_extension": extension,
        "mime_type": mime_type,
        "file_size": file_size,
    }
