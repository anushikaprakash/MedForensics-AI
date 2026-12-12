"""Truthful per-evidence routing for the six accepted forensic integrations."""

from __future__ import annotations

import json
from pathlib import Path

from .constants import DISPLAY_NAMES


NETWORK_EXTENSIONS = {".pcap", ".pcapng", ".cap"}
MEMORY_EXTENSIONS = {".raw", ".mem", ".vmem", ".dmp", ".lime", ".dd"}
DISK_EXTENSIONS = {".img", ".dd", ".raw", ".e01", ".001", ".vhd", ".vhdx", ".vmdk", ".zip"}
METADATA_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff", ".bmp", ".webp",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".rtf",
    ".mp3", ".mp4", ".mov", ".avi", ".wav", ".zip", ".7z", ".exe", ".dll",
}


LEGACY_CATEGORIES = {
    "Medical Device Log": "STRUCTURED LOG / AUDIT EVIDENCE",
    "EHR Access Log": "STRUCTURED LOG / AUDIT EVIDENCE",
    "Hospital Server Log": "STRUCTURED LOG / AUDIT EVIDENCE",
    "Network Log": "STRUCTURED LOG / AUDIT EVIDENCE",
    "Firewall Log": "STRUCTURED LOG / AUDIT EVIDENCE",
    "Authentication Log": "STRUCTURED LOG / AUDIT EVIDENCE",
    "Incident Note": "STRUCTURED LOG / AUDIT EVIDENCE",
    "Disk Image": "DISK / LOGICAL FORENSIC IMAGE",
    "Memory Image": "MEMORY EVIDENCE",
    "Packet Capture": "NETWORK CAPTURE EVIDENCE",
    "Media or Document": "METADATA-BEARING EVIDENCE",
    "Other": "GENERAL FILE EVIDENCE",
}


REQUIREMENTS = {
    "autopsy": "Requires a disk image, logical forensic image, or supported filesystem-oriented source.",
    "volatility3": "Requires verified memory-image evidence such as RAW, MEM, VMEM, DMP, or LiME.",
    "tshark": "Requires PCAP/PCAPNG network-capture evidence.",
    "wireshark": "Requires PCAP/PCAPNG network-capture evidence.",
    "yara": "Requires an appropriate preserved file, suspicious sample, script, document, memory image, or disk artifact.",
    "exiftool": "Requires a metadata-bearing file supported by ExifTool.",
}


def evidence_category(evidence) -> str:
    value = (evidence.evidence_type or "General File Evidence").strip()
    return LEGACY_CATEGORIES.get(value, value).upper()


def evidence_extension(evidence) -> str:
    return (evidence.file_extension or Path(evidence.original_filename).suffix).lower()


def format_label(evidence) -> str:
    if getattr(evidence, "detected_format", None):
        return evidence.detected_format
    extension = evidence_extension(evidence)
    return extension.lstrip(".").upper() or (evidence.mime_type or "Unknown format")


def compatibility(evidence, tool_id: str) -> dict:
    category = evidence_category(evidence)
    extension = evidence_extension(evidence)
    if tool_id == "autopsy":
        applicable = category == "DISK / LOGICAL FORENSIC IMAGE" and extension in DISK_EXTENSIONS
    elif tool_id == "volatility3":
        applicable = category == "MEMORY EVIDENCE" and extension in MEMORY_EXTENSIONS
    elif tool_id in {"tshark", "wireshark"}:
        applicable = category == "NETWORK CAPTURE EVIDENCE" and extension in NETWORK_EXTENSIONS
    elif tool_id == "yara":
        applicable = category != "NETWORK CAPTURE EVIDENCE"
    elif tool_id == "exiftool":
        applicable = category == "METADATA-BEARING EVIDENCE" or extension in METADATA_EXTENSIONS
    else:
        applicable = False
    return {
        "id": tool_id,
        "name": DISPLAY_NAMES[tool_id],
        "compatible": applicable,
        "category": category,
        "current_format": format_label(evidence),
        "requirement": REQUIREMENTS[tool_id],
        "reason": (
            f"Applicable to this {category.lower()} item ({format_label(evidence)})."
            if applicable else
            f"Not applicable to current evidence: {format_label(evidence)} / {category}. {REQUIREMENTS[tool_id]}"
        ),
    }


def compatibility_matrix(evidence) -> list[dict]:
    return [compatibility(evidence, tool_id) for tool_id in DISPLAY_NAMES]


def compatible_tool_ids(evidence) -> list[str]:
    return [item["id"] for item in compatibility_matrix(evidence) if item["compatible"]]


def stored_compatible_tool_ids(evidence) -> list[str]:
    try:
        stored = json.loads(evidence.compatible_tools_json or "[]")
    except (TypeError, json.JSONDecodeError):
        stored = []
    return stored if isinstance(stored, list) else []
