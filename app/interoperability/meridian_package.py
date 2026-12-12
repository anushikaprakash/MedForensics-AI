"""Versioned, truth-free Meridian evidence-package contract."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import PurePosixPath

SCHEMA_VERSION = "1.0"
MANIFEST_NAME = "evidence_manifest.json"
SOURCE_ENVIRONMENT = "Meridian Care Hospital Digital Twin"
SUPPORTED_FORMATS = {"JSON", "CSV", "LOG", "TXT", "PCAP", "PNG", "ZIP"}
SUPPORTED_CATEGORIES = {
    "authentication", "firewall_network", "ehr_audit", "file_activity",
    "system_application", "device_telemetry",
}
SHA256 = re.compile(r"^[0-9a-f]{64}$")
RUN_REFERENCE = re.compile(r"^SIM-[0-9]{4}-[0-9]{4,}$")
PROHIBITED_KEYS = {
    "scenario", "scenario_id", "scenario_code", "scenario_name", "ground_truth",
    "truth", "expected_label", "expected_prediction", "expected_findings",
    "attack_type", "malicious", "rule_expectation",
}


class PackageValidationError(ValueError):
    """A portable package does not satisfy the public contract."""


def canonical_bytes(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def manifest_digest(manifest: dict) -> str:
    payload = dict(manifest)
    payload.pop("manifest_sha256", None)
    return hashlib.sha256(canonical_bytes(payload)).hexdigest()


def safe_filename(value: str) -> bool:
    path = PurePosixPath(str(value or ""))
    return bool(value) and not path.is_absolute() and len(path.parts) == 1 and path.name == value and value not in {".", ".."}


def _walk_keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield str(key).lower()
            yield from _walk_keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_keys(child)


def validate_manifest(manifest: dict) -> dict:
    if not isinstance(manifest, dict):
        raise PackageValidationError("Package manifest must be a JSON object.")
    if PROHIBITED_KEYS & set(_walk_keys(manifest)):
        raise PackageValidationError("Package manifest contains protected or answer-bearing metadata.")
    required = {"package_schema_version", "package_id", "source_environment",
                "source_environment_version", "source_run_reference", "synthetic",
                "generator_version", "artifacts", "manifest_sha256"}
    if set(manifest) != required:
        raise PackageValidationError("Package manifest fields do not match schema 1.0.")
    if manifest["package_schema_version"] != SCHEMA_VERSION:
        raise PackageValidationError("Unsupported evidence-package schema version.")
    if manifest["source_environment"] != SOURCE_ENVIRONMENT or manifest["synthetic"] is not True:
        raise PackageValidationError("Package source or synthetic provenance is invalid.")
    if not RUN_REFERENCE.fullmatch(str(manifest["source_run_reference"])):
        raise PackageValidationError("Package run reference is invalid.")
    if manifest["package_id"] != f"MERIDIAN-PKG-{manifest['source_run_reference']}":
        raise PackageValidationError("Package identifier is invalid.")
    artifacts = manifest["artifacts"]
    if not isinstance(artifacts, list) or not artifacts:
        raise PackageValidationError("Package must declare at least one artifact.")
    filenames, identifiers = set(), set()
    expected = {"artifact_id", "filename", "format", "source_category", "record_count", "sha256"}
    for row in artifacts:
        if not isinstance(row, dict) or set(row) != expected:
            raise PackageValidationError("Artifact descriptor is invalid.")
        if not safe_filename(row["filename"]) or row["filename"] == MANIFEST_NAME:
            raise PackageValidationError("Artifact filename is unsafe.")
        if row["filename"] in filenames or row["artifact_id"] in identifiers:
            raise PackageValidationError("Duplicate package artifact declaration.")
        if row["format"] not in SUPPORTED_FORMATS or row["source_category"] not in SUPPORTED_CATEGORIES:
            raise PackageValidationError("Unsupported artifact format or source category.")
        if isinstance(row["record_count"], bool) or not isinstance(row["record_count"], int) or row["record_count"] < 0:
            raise PackageValidationError("Artifact record count is invalid.")
        if not SHA256.fullmatch(str(row["sha256"])):
            raise PackageValidationError("Artifact SHA-256 is invalid.")
        filenames.add(row["filename"]); identifiers.add(row["artifact_id"])
    if not SHA256.fullmatch(str(manifest["manifest_sha256"])) or manifest_digest(manifest) != manifest["manifest_sha256"]:
        raise PackageValidationError("Package manifest SHA-256 mismatch.")
    return manifest
