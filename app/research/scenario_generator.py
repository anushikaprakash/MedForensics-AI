"""Deterministic generators for seven synthetic healthcare evidence sources."""

import csv
import hashlib
import io
import json
from pathlib import Path

from .ground_truth import build_ground_truth, canonical_json, sha256_bytes, write_ground_truth
from .scenario_registry import SOURCE_FILES, build_scenario

FIELDS = (
    "timestamp", "username", "actor", "ip_address", "hostname", "device_id",
    "event_action", "description", "severity", "event_category", "source_system",
)


def _record(event, source_system):
    return {field: event.get(field, source_system if field == "source_system" else "") for field in FIELDS}


def _csv_bytes(events, source_system):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(_record(event, source_system) for event in events)
    return stream.getvalue().encode("utf-8")


def _json_bytes(events, source_system):
    return canonical_json({"events": [_record(event, source_system) for event in events]})


def _line(event, source_system):
    values = _record(event, source_system)
    order = ("timestamp", "severity", "source_system", "event_category", "event_action", "username", "actor", "ip_address", "hostname", "device_id", "description")
    parts = []
    for key in order:
        value = values.get(key)
        if value not in (None, ""):
            safe = str(value).replace('"', "'")
            parts.append(f'{key}="{safe}"')
    return " ".join(parts)


def _text_bytes(events, source_system):
    return ("\n".join(_line(event, source_system) for event in events) + "\n").encode("utf-8")


def _bundle_hash(file_hashes):
    return sha256_bytes(canonical_json(file_hashes))


def generate_scenario_dataset(code: str, seed: int, output: Path, target_event_count=None, overwrite=False):
    """Write deterministic evidence and truth. Refuses replacement unless explicit."""

    scenario = build_scenario(code, seed, target_event_count)
    if output.exists() and any(output.iterdir()) and not overwrite:
        raise FileExistsError("Research dataset already exists; use explicit overwrite confirmation.")
    output.mkdir(parents=True, exist_ok=True)
    evidence_dir = output / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    grouped = {}
    for event in scenario["events"]:
        grouped.setdefault(event["source"], []).append(dict(event))

    enriched, evidence_manifest = [], []
    for source, events in sorted(grouped.items()):
        filename, evidence_type, source_system, mimetype = SOURCE_FILES[source]
        path = evidence_dir / filename
        suffix = path.suffix.lower()
        if suffix == ".csv":
            content = _csv_bytes(events, source_system)
            prefix, start = "CSV row", 2
        elif suffix == ".json":
            content = _json_bytes(events, source_system)
            prefix, start = "JSON record", 1
        else:
            content = _text_bytes(events, source_system)
            prefix, start = "LOG line" if suffix == ".log" else "TXT line", 1
        path.write_bytes(content)
        evidence_manifest.append({
            "filename": filename,
            "evidence_type": evidence_type,
            "source_system": source_system,
            "mime_type": mimetype,
            "sha256": hashlib.sha256(content).hexdigest(),
            "record_count": len(events),
        })
        for index, event in enumerate(events, start=start):
            event["evidence_filename"] = filename
            event["raw_reference"] = f"{prefix} {index}"
            if suffix in {".log", ".txt"}:
                event["expected_description"] = _line(event, source_system)
            enriched.append(event)

    truth = build_ground_truth(scenario, enriched)
    ground_truth_hash = write_ground_truth(output / "ground_truth.json", truth)
    dataset_hash = _bundle_hash([{key: item[key] for key in ("filename", "sha256")} for item in evidence_manifest])
    scenario_manifest = {
        "scenario_id": code,
        "scenario_name": scenario["metadata"].name,
        "scenario_version": scenario["metadata"].ground_truth_version,
        "seed": seed,
        "dataset_size": len(enriched),
        "evidence": evidence_manifest,
        "synthetic_dataset_hash": dataset_hash,
        "ground_truth_hash": ground_truth_hash,
        "integrity_label": "Research Artifact Integrity Hash",
    }
    manifest_content = canonical_json(scenario_manifest)
    (output / "scenario_manifest.json").write_bytes(manifest_content)
    readme = (
        f"# {code} — Synthetic Research Dataset\n\n"
        f"Seed: `{seed}`  \nGround-truth version: `{scenario['metadata'].ground_truth_version}`\n\n"
        "This directory contains fictional, deterministic log evidence for controlled local research. "
        "It contains no real patient, hospital, employee, credential, malware, or exploit data.\n"
    )
    (output / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    return {
        "directory": output,
        "scenario": scenario,
        "ground_truth": truth,
        "ground_truth_hash": ground_truth_hash,
        "dataset_hash": dataset_hash,
        "scenario_manifest_hash": hashlib.sha256(manifest_content).hexdigest(),
        "evidence_manifest": evidence_manifest,
    }

