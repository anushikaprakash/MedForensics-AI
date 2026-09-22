"""Deterministic parser-compatible evidence artifacts for completed Digital Twin runs."""

from dataclasses import asdict, dataclass
from pathlib import Path
import csv
import hashlib
import io
import json
import re
import shutil
from uuid import uuid4

from flask import current_app

from app.security.audit import record_event

from .foundation import MeridianDomain
from .ground_truth import assert_evidence_events_are_truth_free
from .run_management import NORMAL_RUN_MODE, reproduce_normal_run
from .scenario_runs import SCENARIO_RUN_MODE, reproduce_scenario_run


EVIDENCE_GENERATOR_VERSION = "meridian-evidence-1.0"
MANIFEST_FILENAME = "artifact_manifest.json"
SAFE_RUN_REFERENCE = re.compile(r"^SIM-\d{4}-\d{4,}$")


class EvidenceGenerationError(RuntimeError):
    """Safe failure for unsupported, incomplete, unsafe, or mutable generation state."""


@dataclass(frozen=True)
class ArtifactDescriptor:
    artifact_id: str
    source_category: str
    filename: str
    format: str
    parser: str
    record_count: int
    byte_count: int
    content_sha256: str
    synthetic_source: str = "Meridian Care Hospital Digital Twin"


ARTIFACT_SPECS = {
    "authentication": ("authentication", ".json", "Generic JSON Parser"),
    "firewall_network": ("firewall-network", ".csv", "Generic CSV Parser"),
    "ehr_audit": ("ehr-audit", ".csv", "Generic CSV Parser"),
    "file_activity": ("file-activity", ".log", "Generic Synthetic Log Parser"),
    "system_application": ("system-application", ".log", "Generic Synthetic Log Parser"),
    "device_telemetry": ("device-telemetry", ".json", "Generic JSON Parser"),
}


def artifact_root() -> Path:
    upload_root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    root = (upload_root / "generated" / "digital-twin").resolve()
    if not root.is_relative_to(upload_root):
        raise EvidenceGenerationError("Unsafe generated-artifact root.")
    root.mkdir(parents=True, exist_ok=True)
    if root.is_symlink():
        raise EvidenceGenerationError("Generated-artifact root cannot be a symbolic link.")
    return root


def run_artifact_directory(run_reference: str, *, create=False) -> Path:
    if not SAFE_RUN_REFERENCE.fullmatch(str(run_reference or "")):
        raise EvidenceGenerationError("Invalid simulation run reference for artifact storage.")
    root = artifact_root()
    directory = (root / run_reference).resolve()
    if not directory.is_relative_to(root):
        raise EvidenceGenerationError("Unsafe generated-artifact path.")
    if directory.exists() and directory.is_symlink():
        raise EvidenceGenerationError("Generated-artifact directory cannot be a symbolic link.")
    if create:
        directory.mkdir(parents=False, exist_ok=True)
    return directory


def _source_group(event: dict) -> str:
    category = event.get("category")
    if event.get("source_type") == "Medical Device" or category == "Medical Device":
        return "device_telemetry"
    return {
        "Authentication": "authentication", "Network": "firewall_network",
        "EHR Access": "ehr_audit", "File Activity": "file_activity",
    }.get(category, "system_application")


def _severity(event):
    action = str(event.get("action", ""))
    result = str(event.get("result", ""))
    if any(word in action for word in ("DEGRADATION", "MISMATCH", "ALERT", "MODIFICATION")):
        return "High"
    if result in {"DENIED", "CONFLICTING", "INCOMPLETE"} or "ANOMALY" in action or "INDICATOR" in action:
        return "Medium"
    return "Informational"


def _observable_record(event: dict, domain: MeridianDomain) -> dict:
    source_id = event.get("source_id")
    source = None
    for collection in ("workstations", "systems", "devices"):
        source = next((row for row in domain.manifest()[collection] if row["id"] == source_id), None)
        if source:
            break
    metadata = event.get("metadata") or {}
    assert_evidence_events_are_truth_free([event])
    record = {
        "timestamp": event["timestamp"].isoformat(),
        "source_system": source_id or event.get("source_type") or "Meridian Synthetic Source",
        "event_category": event.get("category") or "System",
        "event_action": event.get("action"),
        "actor": event.get("actor_id"),
        "username": event.get("actor_id"),
        "ip_address": source.get("ip_address") if source else None,
        "hostname": source.get("hostname") if source else None,
        "device_id": source_id if event.get("source_type") == "Medical Device" else None,
        "severity": _severity(event),
        "result": event.get("result"),
        "destination_system": event.get("target_system_id"),
        "network_segment": event.get("network_id"),
        "description": event.get("message"),
        "synthetic_source": "Meridian Care Hospital Digital Twin",
    }
    if _source_group(event) == "ehr_audit":
        record["record_id"] = metadata.get("record_id")
    if _source_group(event) == "file_activity":
        record["synthetic_path"] = metadata.get("synthetic_file_id") or metadata.get("synthetic_file_set") or f"/synthetic/meridian/shared/{event['event_id']}.dat"
    return {key: value for key, value in record.items() if value is not None}


CSV_FIELDS = ("timestamp", "source_system", "event_category", "event_action", "actor",
              "username", "ip_address", "hostname", "device_id", "severity", "result",
              "destination_system", "network_segment", "record_id", "synthetic_path",
              "description", "synthetic_source")


def _json_bytes(records):
    return json.dumps({"events": records}, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8") + b"\n"


def _csv_bytes(records):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for record in records:
        writer.writerow(record)
    return stream.getvalue().encode("utf-8")


def _log_bytes(records):
    lines = []
    for row in records:
        values = [
            row["timestamp"], row["severity"], row["source_system"],
            f"category={json.dumps(row['event_category'])}",
            f"action={row['event_action']}", f"result={row.get('result', 'OBSERVED')}",
        ]
        for key in ("username", "ip_address", "hostname", "device_id", "destination_system", "synthetic_path"):
            if row.get(key):
                values.append(f"{key}={json.dumps(row[key])}")
        values.append(row["description"].replace("\r", " ").replace("\n", " "))
        lines.append(" | ".join(values))
    return ("\n".join(lines) + "\n").encode("utf-8")


def _event_stream(run):
    if run.run_mode == SCENARIO_RUN_MODE:
        return reproduce_scenario_run(run)["events"]
    if run.run_mode == NORMAL_RUN_MODE:
        return reproduce_normal_run(run)["events"]
    raise EvidenceGenerationError("This simulation run type does not support Phase 7 evidence generation.")


def _planned_artifacts(run, events):
    domain = MeridianDomain(run.hospital)
    groups = {key: [] for key in ARTIFACT_SPECS}
    for event in events:
        if not isinstance(event.get("timestamp"), __import__("datetime").datetime):
            raise EvidenceGenerationError("Every event requires a valid timestamp.")
        groups[_source_group(event)].append(_observable_record(event, domain))
    planned = []
    serializers = {".json": _json_bytes, ".csv": _csv_bytes, ".log": _log_bytes}
    for group, records in groups.items():
        if not records:
            continue
        slug, extension, parser = ARTIFACT_SPECS[group]
        filename = f"{slug}_{run.session_reference}{extension}"
        content = serializers[extension](records)
        descriptor = ArtifactDescriptor(
            artifact_id=f"ART-{run.session_reference}-{slug.upper()}", source_category=group,
            filename=filename, format=extension[1:].upper(), parser=parser,
            record_count=len(records), byte_count=len(content),
            content_sha256=hashlib.sha256(content).hexdigest(),
        )
        planned.append((descriptor, content))
    if not planned or sum(item[0].record_count for item in planned) != len(events):
        raise EvidenceGenerationError("Event grouping did not produce a complete, non-duplicated artifact set.")
    return planned


def _manifest(run, planned):
    return {
        "manifest_version": "1.0", "generation_version": EVIDENCE_GENERATOR_VERSION,
        "run_reference": run.session_reference, "synthetic_source": "Meridian Care Hospital Digital Twin",
        "status": "COMPLETE", "event_stream_digest": run.event_stream_digest,
        "artifact_count": len(planned), "record_count": sum(row.record_count for row, _ in planned),
        "artifacts": [asdict(row) for row, _ in planned],
        "provenance": "Simulation Run -> Synthetic Activity Events -> Evidence Generation Adapter",
        "ingestion_status": "NOT_INGESTED",
    }


def _manifest_bytes(manifest):
    return json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=True).encode("utf-8") + b"\n"


def generate_evidence_artifacts(run, actor=None):
    if run is None or run.status != "Completed":
        raise EvidenceGenerationError("Only a completed Simulation Run can generate evidence artifacts.")
    record_event("Synthetic evidence generation requested", "Digital Twin", user=actor,
                 target_type="SimulationSession", target_id=run.id, target_reference=run.session_reference,
                 details={"generation_version": EVIDENCE_GENERATOR_VERSION})
    directory = run_artifact_directory(run.session_reference)
    try:
        events = _event_stream(run)
        assert_evidence_events_are_truth_free(events)
        planned = _planned_artifacts(run, events)
        manifest = _manifest(run, planned)
        expected = {row.filename: content for row, content in planned}
        expected[MANIFEST_FILENAME] = _manifest_bytes(manifest)
        if directory.exists():
            actual_names = {path.name for path in directory.iterdir() if path.is_file()}
            if actual_names != set(expected) or any((directory / name).read_bytes() != content for name, content in expected.items()):
                raise EvidenceGenerationError("Existing finalized artifacts differ; silent overwrite is forbidden.")
            record_event("Synthetic evidence artifacts verified", "Digital Twin", user=actor,
                         target_type="SimulationSession", target_id=run.id, target_reference=run.session_reference,
                         details={"artifact_count": len(planned), "matches": True})
            return manifest
        root = artifact_root()
        staging = (root / f".generating-{uuid4().hex}").resolve()
        if not staging.is_relative_to(root):
            raise EvidenceGenerationError("Unsafe artifact staging path.")
        staging.mkdir()
        try:
            for name, content in expected.items():
                if Path(name).name != name:
                    raise EvidenceGenerationError("Unsafe generated filename.")
                (staging / name).write_bytes(content)
            staging.replace(directory)
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        for descriptor, _ in planned:
            record_event("Synthetic evidence artifact generated", "Digital Twin", user=actor,
                         target_type="SimulationSession", target_id=run.id, target_reference=run.session_reference,
                         details={"artifact_id": descriptor.artifact_id, "source_category": descriptor.source_category,
                                  "content_sha256": descriptor.content_sha256, "record_count": descriptor.record_count})
        return manifest
    except Exception as error:
        record_event("Synthetic evidence generation failed", "Digital Twin", "Failed", user=actor,
                     target_type="SimulationSession", target_id=run.id, target_reference=run.session_reference,
                     details={"failure_type": type(error).__name__})
        if isinstance(error, EvidenceGenerationError):
            raise
        raise EvidenceGenerationError("Synthetic evidence generation failed safely.") from error


def load_artifact_manifest(run_reference: str) -> dict:
    path = run_artifact_directory(run_reference) / MANIFEST_FILENAME
    if not path.is_file():
        raise EvidenceGenerationError("Artifact manifest was not found.")
    return json.loads(path.read_text(encoding="utf-8"))


def verify_evidence_artifacts(run_reference: str, actor=None) -> dict:
    directory = run_artifact_directory(run_reference)
    manifest = load_artifact_manifest(run_reference)
    results = []
    for descriptor in manifest["artifacts"]:
        filename = descriptor["filename"]
        if Path(filename).name != filename:
            raise EvidenceGenerationError("Unsafe filename in artifact manifest.")
        path = (directory / filename).resolve()
        if not path.is_relative_to(directory):
            raise EvidenceGenerationError("Unsafe artifact path.")
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        results.append({"artifact_id": descriptor["artifact_id"], "filename": filename,
                        "expected_sha256": descriptor["content_sha256"], "actual_sha256": actual,
                        "verified": actual == descriptor["content_sha256"]})
    verified = bool(results) and all(row["verified"] for row in results)
    record_event("Synthetic evidence artifact digest verified", "Digital Twin", "Success" if verified else "Failed",
                 target_type="SimulationSession", target_reference=run_reference, user=actor,
                 details={"artifact_count": len(results), "verified": verified})
    return {"run_reference": run_reference, "verified": verified, "artifacts": results}
