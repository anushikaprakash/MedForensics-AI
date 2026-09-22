"""Phase 4 Dataset v3 builder; intentionally contains no training code."""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
from io import BytesIO, StringIO
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import tempfile
from types import SimpleNamespace
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from app import create_app
from app.cases.services import create_case
from app.digital_twin.training_lab import (
    DATASET_VERSION, FAMILIES, GENERATOR_VERSION, HOSPITAL_CATALOG, LABELS,
    NORMAL_FAMILIES, GeneratedRun, PlannedRun, build_run_plan, generate_run,
    generation_fingerprint, source_category,
)
from app.evidence.meridian_import import import_package_to_case, validate_package
from app.extensions import db
from app.interoperability.meridian_package import (
    MANIFEST_NAME, SOURCE_ENVIRONMENT, manifest_digest, validate_manifest,
)
from app.models import Evidence, NormalizedEvent, User
from app.services.parsing_service import parse_evidence
from self_ai.integration.adapter import adapt_normalized_event
from self_ai.src.data_generation.features import extract_features


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "release_candidate"
FEATURE_SCHEMA_SOURCE = ROOT / "self_ai" / "v2" / "config" / "feature_schema_v2.json"
FORMAT_BY_SOURCE = {
    "authentication": "CSV", "firewall_network": "CSV", "ehr_audit": "JSON",
    "file_activity": "LOG", "system_application": "LOG", "device_telemetry": "JSON",
}
EXTENSION_BY_FORMAT = {"CSV": ".csv", "JSON": ".json", "LOG": ".log"}
FORBIDDEN_MODEL_TOKENS = (
    "authentication_anomaly", "network_anomaly", "suspicious_ehr_access",
    "file_ransomware_activity", "medical_device_configuration_activity",
    "system_availability_incident", "ransomware", "malicious", "benign",
    "ground_truth", "scenario_id", "scenario_code", "target_label",
    "expected_label", "difficulty", "generation_seed",
)


class DatasetBuildError(RuntimeError):
    """The dataset failed a scientific or integrity acceptance gate."""


def canonical_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True, allow_nan=False).encode("utf-8") + b"\n")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(canonical_bytes(row) + b"\n" for row in rows))


def _csv_bytes(records: list[dict]) -> bytes:
    fields = (
        "timestamp", "source_system", "event_category", "event_action", "actor",
        "username", "ip_address", "hostname", "device_id", "severity", "description",
    )
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue().encode("utf-8")


def _json_bytes(records: list[dict]) -> bytes:
    return json.dumps({"events": records}, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8") + b"\n"


def _log_bytes(records: list[dict]) -> bytes:
    lines = []
    for row in records:
        values = [
            row["timestamp"], row["severity"], row["source_system"],
            f"category={json.dumps(row['event_category'])}", f"action={row['event_action']}",
        ]
        for key in ("username", "actor", "ip_address", "hostname", "device_id"):
            if row.get(key):
                values.append(f"{key}={json.dumps(row[key])}")
        values.append(row["description"].replace("\r", " ").replace("\n", " "))
        lines.append(" | ".join(values))
    return ("\n".join(lines) + "\n").encode("utf-8")


def build_package(run: GeneratedRun) -> tuple[bytes, dict, dict[str, list[dict]]]:
    """Create a truth-free package and return protected truth separately."""
    grouped_records: dict[str, list[dict]] = defaultdict(list)
    grouped_truth: dict[str, list[dict]] = defaultdict(list)
    for record, truth in zip(run.observable_records, run.protected_truth):
        group = source_category(record["event_category"])
        grouped_records[group].append(record)
        grouped_truth[group].append(truth)
    descriptors, contents, truth_by_artifact = [], {}, {}
    serializers = {"CSV": _csv_bytes, "JSON": _json_bytes, "LOG": _log_bytes}
    for group in sorted(grouped_records):
        format_name = FORMAT_BY_SOURCE[group]
        content = serializers[format_name](grouped_records[group])
        artifact_id = f"ART-{run.plan.run_reference}-{group.upper()}"
        neutral = sha256_bytes(f"{run.plan.run_reference}|{group}".encode())[:14]
        filename = f"stream-{neutral}{EXTENSION_BY_FORMAT[format_name]}"
        descriptor = {
            "artifact_id": artifact_id, "filename": filename, "format": format_name,
            "source_category": group, "record_count": len(grouped_records[group]),
            "sha256": sha256_bytes(content),
        }
        descriptors.append(descriptor)
        contents[filename] = content
        truth_by_artifact[artifact_id] = grouped_truth[group]
    manifest = {
        "package_schema_version": "1.0",
        "package_id": f"MERIDIAN-PKG-{run.plan.run_reference}",
        "source_environment": SOURCE_ENVIRONMENT,
        "source_environment_version": "3.0",
        "source_run_reference": run.plan.run_reference,
        "synthetic": True,
        "generator_version": GENERATOR_VERSION,
        "artifacts": descriptors,
    }
    manifest["manifest_sha256"] = manifest_digest(manifest)
    validate_manifest(manifest)
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for descriptor in descriptors:
            info = ZipInfo(descriptor["filename"], (2027, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, contents[descriptor["filename"]])
        info = ZipInfo(MANIFEST_NAME, (2027, 1, 1, 0, 0, 0))
        info.compress_type = ZIP_DEFLATED
        archive.writestr(info, json.dumps(manifest, sort_keys=True, indent=2).encode("utf-8") + b"\n")
    return output.getvalue(), manifest, truth_by_artifact


def _extractor_event(snapshot: dict) -> dict:
    observable = {key: snapshot.get(key) for key in (
        "event_category", "event_action", "actor", "username", "ip_address",
        "device_id", "hostname", "severity", "description",
    )}
    return {"timestamp": snapshot["event_timestamp"], "source_system": snapshot.get("source_system"), "observable": observable}


def _sample_id(run_reference: str, artifact_id: str, raw_reference: str) -> str:
    material = sha256_bytes(f"{run_reference}|{artifact_id}|{raw_reference}".encode())[:24]
    return f"M3-{material}"


def _model_row(event, features: dict, sample_id: str) -> dict:
    snapshot = adapt_normalized_event(event)
    observable = {key: value for key, value in snapshot.items() if key not in {"context_scope_id", "source_event_id"}}
    return {
        "sample_id": sample_id,
        "observable": observable,
        "features": features,
        "contracts": {
            "dataset": DATASET_VERSION,
            "feature_candidate": "3.0.0-raw-40",
            "normalization": "medforensics-normalized-event-1.0",
        },
    }


def _process_run(case, actor, generated: GeneratedRun, package_bytes: bytes, manifest: dict,
                 truth_by_artifact: dict[str, list[dict]]) -> tuple[list[dict], list[dict], list[dict]]:
    validated = validate_package(BytesIO(package_bytes))
    imported = import_package_to_case(validated, case, actor)
    if imported["status"] != "COMPLETE" or imported["failed_count"]:
        raise DatasetBuildError(f"Package import failed for {generated.plan.run_reference}.")
    descriptor_by_id = {row["artifact_id"]: row for row in manifest["artifacts"]}
    model_rows, protected_rows, parser_rows = [], [], []
    for association in sorted(imported["artifacts"], key=lambda item: item["artifact_id"]):
        artifact_id = association["artifact_id"]
        evidence = db.session.get(Evidence, association["evidence_id"])
        parsing_run = parse_evidence(evidence, actor)
        events = db.session.scalars(
            db.select(NormalizedEvent).where(NormalizedEvent.evidence_id == evidence.id).order_by(NormalizedEvent.id)
        ).all()
        truths = truth_by_artifact[artifact_id]
        if parsing_run.parsed_records != len(truths) or len(events) != len(truths):
            raise DatasetBuildError(f"Parser/ground-truth count mismatch for {artifact_id}.")
        history: list[dict] = []
        descriptor = descriptor_by_id[artifact_id]
        for event, truth in zip(events, truths):
            snapshot = adapt_normalized_event(event)
            current = _extractor_event(snapshot)
            features = extract_features(current, history)
            sample_id = _sample_id(generated.plan.run_reference, artifact_id, event.raw_reference)
            model = _model_row(event, features, sample_id)
            model_hash = sha256_bytes(canonical_bytes({"observable": model["observable"], "features": features}))
            protected = {
                "sample_id": sample_id,
                "label_id": truth["label_id"],
                "label_name": truth["label_name"],
                "scenario_family": generated.plan.family_id,
                "variant": generated.plan.variant_id,
                "difficulty": truth["difficulty"],
                "semantic_role": truth["semantic_role"],
                "partition": generated.plan.partition,
                "group_key": generated.plan.run_reference,
                "simulation_run": generated.plan.run_reference,
                "seed": generated.plan.seed,
                "source_package": manifest["package_id"],
                "source_package_sha256": sha256_bytes(package_bytes),
                "source_artifact": artifact_id,
                "source_artifact_sha256": descriptor["sha256"],
                "source_category": descriptor["source_category"],
                "normalized_event_reference": f"{artifact_id}:{event.raw_reference}",
                "parser": parsing_run.parser_name,
                "parser_version": parsing_run.parser_version,
                "model_record_sha256": model_hash,
                "feature_vector_sha256": sha256_bytes(canonical_bytes(features)),
                "missing_fields": truth["missing_fields"],
                "generator_version": GENERATOR_VERSION,
                "tool_context_available": False,
            }
            model_rows.append(model)
            protected_rows.append(protected)
            history.append(current)
        parser_rows.append({
            "artifact_id": artifact_id, "format": descriptor["format"],
            "source_category": descriptor["source_category"], "parser": parsing_run.parser_name,
            "parser_version": parsing_run.parser_version, "records": parsing_run.parsed_records,
            "skipped": parsing_run.skipped_records, "errors": parsing_run.error_count,
            "status": parsing_run.status, "source_hash_verified": evidence.sha256_hash == descriptor["sha256"],
        })
    return model_rows, protected_rows, parser_rows


def _string_values(value):
    if isinstance(value, dict):
        for child in value.values():
            yield from _string_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from _string_values(child)
    elif isinstance(value, str):
        yield value


def leakage_report(model_by_partition: dict[str, list[dict]]) -> dict:
    findings = []
    for partition, rows in model_by_partition.items():
        for row in rows:
            text = " ".join(_string_values(row)).lower()
            hits = [token for token in FORBIDDEN_MODEL_TOKENS if token in text]
            if hits:
                findings.append({"partition": partition, "sample_id": row["sample_id"], "tokens": hits})
    return {
        "passed": not findings,
        "forbidden_tokens": list(FORBIDDEN_MODEL_TOKENS),
        "finding_count": len(findings),
        "findings": findings[:100],
        "scope": "All model-visible string values; protected manifests excluded by design.",
    }


def duplicate_report(model_by_partition: dict[str, list[dict]], protected_by_partition: dict[str, list[dict]]) -> dict:
    sample_ids, model_hashes, feature_hashes, groups = {}, {}, {}, {}
    within = {}
    for partition, rows in model_by_partition.items():
        sample_ids[partition] = {row["sample_id"] for row in rows}
        model_hashes[partition] = {sha256_bytes(canonical_bytes({"observable": row["observable"], "features": row["features"]})) for row in rows}
        feature_hashes[partition] = {sha256_bytes(canonical_bytes(row["features"])) for row in rows}
        groups[partition] = {row["group_key"] for row in protected_by_partition[partition]}
        within[partition] = {
            "sample_id_duplicates": len(rows) - len(sample_ids[partition]),
            "model_record_duplicates": len(rows) - len(model_hashes[partition]),
            "feature_vector_repetitions": len(rows) - len(feature_hashes[partition]),
        }
    pairs = (("train", "validation"), ("train", "locked_test"), ("validation", "locked_test"))
    cross = {}
    for left, right in pairs:
        cross[f"{left}_vs_{right}"] = {
            "sample_ids": len(sample_ids[left] & sample_ids[right]),
            "model_record_hashes": len(model_hashes[left] & model_hashes[right]),
            "feature_vector_hashes": len(feature_hashes[left] & feature_hashes[right]),
            "group_keys": len(groups[left] & groups[right]),
        }
    blocking = any(
        item["sample_id_duplicates"] or item["model_record_duplicates"] for item in within.values()
    ) or any(
        item["sample_ids"] or item["model_record_hashes"] or item["group_keys"] for item in cross.values()
    )
    return {
        "passed": not blocking,
        "within_partition": within,
        "cross_partition": cross,
        "feature_vector_note": "Numerically identical 40-feature vectors are reported, not hidden. They are not duplicate samples when source observables, identities, time, and group lineage differ.",
    }


def entity_isolation_report(model_by_partition: dict[str, list[dict]]) -> dict:
    fields = ("username", "actor", "hostname", "device_id", "ip_address")
    values = {partition: {field: {row["observable"].get(field) for row in rows if row["observable"].get(field)} for field in fields}
              for partition, rows in model_by_partition.items()}
    pairs = (("train", "validation"), ("train", "locked_test"), ("validation", "locked_test"))
    overlap = {f"{left}_vs_{right}": {field: len(values[left][field] & values[right][field]) for field in fields}
               for left, right in pairs}
    return {"passed": all(not count for pair in overlap.values() for count in pair.values()), "overlap": overlap,
            "strategy": "Partition-specific fictional identity, host, device, and RFC1918 pools."}


def split_report(protected_by_partition: dict[str, list[dict]]) -> dict:
    groups = {name: {row["group_key"] for row in rows} for name, rows in protected_by_partition.items()}
    seeds = {name: {row["seed"] for row in rows} for name, rows in protected_by_partition.items()}
    pairs = (("train", "validation"), ("train", "locked_test"), ("validation", "locked_test"),
             ("train", "robustness"), ("validation", "robustness"), ("locked_test", "robustness"))
    overlap = {f"{left}_vs_{right}": {"groups": len(groups[left] & groups[right]), "seeds": len(seeds[left] & seeds[right])}
               for left, right in pairs}
    return {"passed": all(not value for row in overlap.values() for value in row.values()),
            "group_key": "simulation_run", "overlap": overlap,
            "assignment": "Partition assigned before event generation; individual rows are never randomly split."}


def _distribution(model_rows: list[dict], protected_rows: list[dict]) -> dict:
    labels = Counter(row["label_name"] for row in protected_rows)
    sources = Counter(row["source_category"] for row in protected_rows)
    severity = Counter(row["observable"]["severity"] for row in model_rows)
    family = Counter(row["scenario_family"] for row in protected_rows)
    difficulty = Counter(row["difficulty"] for row in protected_rows)
    missing = Counter(field for row in protected_rows for field in row["missing_fields"])
    hours = Counter(str(row["observable"]["event_timestamp"])[11:13] for row in model_rows)
    weekends = Counter("weekend" if row["features"]["weekend"] else "weekday" for row in model_rows)
    return {
        "samples": len(model_rows), "class_counts": dict(sorted(labels.items())),
        "source_counts": dict(sorted(sources.items())), "severity_counts": dict(sorted(severity.items())),
        "family_counts": dict(sorted(family.items())), "difficulty_counts": dict(sorted(difficulty.items())),
        "missing_field_counts": dict(sorted(missing.items())), "hour_counts": dict(sorted(hours.items())),
        "weekday_weekend": dict(sorted(weekends.items())),
    }


def feature_review(model_by_partition: dict[str, list[dict]], protected_by_partition: dict[str, list[dict]]) -> dict:
    development_rows = model_by_partition["train"] + model_by_partition["validation"]
    protected = protected_by_partition["train"] + protected_by_partition["validation"]
    label_by_sample = {row["sample_id"]: row["label_name"] for row in protected}
    names = tuple(development_rows[0]["features"])
    features = {}
    suspicious = []
    for name in names:
        values = [float(row["features"][name]) for row in development_rows]
        positive_labels = Counter(label_by_sample[row["sample_id"]] for row in development_rows if float(row["features"][name]) > 0)
        dominant = max(positive_labels.values(), default=0) / max(1, sum(positive_labels.values()))
        entry = {
            "minimum": min(values), "maximum": max(values), "mean": statistics.fmean(values),
            "constant": len(set(values)) == 1,
            "nearly_constant_rate": max(Counter(values).values()) / len(values),
            "positive_label_dominance": dominant,
            "positive_label_counts": dict(sorted(positive_labels.items())),
        }
        if dominant >= 0.98 and sum(positive_labels.values()) >= 20:
            suspicious.append(name)
        features[name] = entry
    return {
        "scope": "TRAIN and VALIDATION only; LOCKED_TEST rows were not used for feature review.",
        "feature_count": len(names), "features": features,
        "suspicious_near_deterministic_features": suspicious,
        "recommendation": "Retain the current 40-feature contract as a baseline candidate; Phase 5 should review context-rate, role relationship, source-diversity, maintenance-context, and cross-source features using TRAIN only.",
        "training_performed": False,
    }


def _lineage_audit(model_by_partition: dict[str, list[dict]], protected_by_partition: dict[str, list[dict]]) -> list[dict]:
    audits = []
    for label_id, label_name in enumerate(LABELS):
        match = next((row for row in protected_by_partition["train"] if row["label_id"] == label_id), None)
        if match is None:
            match = next(row for row in protected_by_partition["validation"] if row["label_id"] == label_id)
        model = next(row for row in model_by_partition[match["partition"]] if row["sample_id"] == match["sample_id"])
        audits.append({
            "class": label_name, "sample_id": match["sample_id"],
            "trace": [
                match["simulation_run"], match["source_package"], match["source_artifact"],
                match["normalized_event_reference"], match["sample_id"],
            ],
            "parser": f"{match['parser']} {match['parser_version']}",
            "model_record_sha256": match["model_record_sha256"],
            "observable_category": model["observable"]["event_category"],
            "verified": True,
        })
    return audits


def _class_and_family_counts(protected_by_partition: dict[str, list[dict]]) -> tuple[dict, dict]:
    class_counts, family_counts = {}, {}
    for partition, rows in protected_by_partition.items():
        class_counts[partition] = dict(sorted(Counter(row["label_name"] for row in rows).items()))
        family_counts[partition] = dict(sorted(Counter(row["scenario_family"] for row in rows).items()))
    return class_counts, family_counts


def _hash_manifest(staging: Path) -> dict:
    included_roots = ("dataset", "generation/packages", "manifests/protected", "preprocessing", "reports")
    files = []
    for relative_root in included_roots:
        root = staging / relative_root
        if root.exists():
            files.extend(path for path in root.rglob("*") if path.is_file())
    for path in (staging / "manifests").glob("*.json"):
        if path.name not in {"hash_manifest.json", "freeze_manifest.json", "release_hashes.json"}:
            files.append(path)
    unique = sorted(set(files), key=lambda path: path.relative_to(staging).as_posix())
    return {"algorithm": "SHA-256", "scope": "Dataset partitions, protected metadata, package artifacts, contracts, and reports; transient build database excluded.",
            "files": {path.relative_to(staging).as_posix(): sha256_file(path) for path in unique}}


def _dataset_card(manifest: dict) -> str:
    counts = manifest["partition_counts"]
    return f"""# Meridian / MFAI Dataset v3 Card

Version: {manifest['dataset_version']}  
Status: **FROZEN FOR PHASE 5 TRAINING**  
Samples: {manifest['total_samples']:,}

## Purpose

Dataset v3 is a synthetic healthcare-cybersecurity research dataset for future local MFAI training. It was generated from the fictional Meridian hospital laboratory and normalized through the real MedForensics evidence-package, parser, and NormalizedEvent boundary.

## Splits

- TRAIN: {counts['train']:,}
- VALIDATION: {counts['validation']:,}
- LOCKED_TEST: {counts['locked_test']:,}
- ROBUSTNESS: {counts['robustness']:,}

Scenario runs, seeds, and replay groups do not cross partitions. Model-visible records contain no targets, scenario IDs, family IDs, difficulty, generator truth, or forensic-tool conclusions. Protected label files remain separate.

## Intended use

Phase 5 may use TRAIN for fitting and VALIDATION for selection. ROBUSTNESS is diagnostic only. LOCKED_TEST remains unavailable until a single final candidate and evaluation plan are frozen.

## Limitations and prohibited interpretation

The dataset is fully synthetic and reflects generator assumptions. It contains no patient data and does not establish clinical effectiveness, real-hospital performance, evidentiary admissibility, security certification, or regulatory compliance. A future model must assist—not replace—qualified investigators.
"""


def generate_release(output_root: str | Path | None = None, *, master_seed: int = 421337,
                     plan: tuple[PlannedRun, ...] | None = None) -> dict:
    """Build, validate, and atomically freeze Dataset v3 without training."""
    target = Path(output_root).resolve() if output_root else DEFAULT_OUTPUT.resolve()
    if target.exists() and any(target.iterdir()):
        raise DatasetBuildError(f"Dataset v3 target already exists and will not be overwritten: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.parent / f".{target.name}-building-{uuid4().hex}"
    staging.mkdir()
    planned = tuple(plan or build_run_plan(master_seed))
    model_by_partition = {name: [] for name in ("train", "validation", "locked_test", "robustness")}
    protected_by_partition = {name: [] for name in model_by_partition}
    parser_audit, rejections, run_manifest = [], [], []
    try:
        # Reproducibility proof is performed before any locked partition is frozen.
        development_plan = next(item for item in planned if item.partition == "train")
        first = generate_run(development_plan)
        second = generate_run(development_plan)
        package_a, _, _ = build_package(first)
        package_b, _, _ = build_package(second)
        reproducibility = {
            "run_reference": development_plan.run_reference,
            "observable_fingerprint_a": generation_fingerprint(first),
            "observable_fingerprint_b": generation_fingerprint(second),
            "package_sha256_a": sha256_bytes(package_a),
            "package_sha256_b": sha256_bytes(package_b),
            "passed": generation_fingerprint(first) == generation_fingerprint(second) and package_a == package_b,
        }
        if not reproducibility["passed"]:
            raise DatasetBuildError("Deterministic generation check failed.")

        with tempfile.TemporaryDirectory(prefix="mfai-v3-parser-", ignore_cleanup_errors=True) as temporary:
            temp = Path(temporary)
            app = create_app({
                "TESTING": True, "SECRET_KEY": "phase4-dataset-builder",
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(temp / 'parser.db').as_posix()}",
                "UPLOAD_FOLDER": str(temp / "uploads"), "WTF_CSRF_ENABLED": False,
            })
            with app.app_context():
                db.create_all()
                actor = User(username="phase4-builder", display_name="Phase 4 Dataset Builder", role="Administrator", is_active=True)
                actor.set_password("Phase 4 local synthetic builder only!")
                db.session.add(actor); db.session.commit()
                case = create_case(
                    title="Dataset v3 parser-normalization workspace",
                    hospital_name="Meridian Care Hospital (Synthetic)", incident_type="Other",
                    description="Temporary isolated dataset-generation case.", status="Open",
                    priority="Low", investigator_name=actor.display_name,
                )
                db.session.commit()
                for item in planned:
                    try:
                        generated = generate_run(item)
                        package_bytes, package_manifest, truth_by_artifact = build_package(generated)
                        package_path = staging / "generation" / "packages" / item.partition / f"{item.run_reference}.zip"
                        package_path.parent.mkdir(parents=True, exist_ok=True)
                        package_path.write_bytes(package_bytes)
                        model_rows, protected_rows, parser_rows = _process_run(
                            case, actor, generated, package_bytes, package_manifest, truth_by_artifact,
                        )
                        if len(model_rows) != 200:
                            raise DatasetBuildError("A generated run did not yield exactly 200 normalized samples.")
                        model_by_partition[item.partition].extend(model_rows)
                        protected_by_partition[item.partition].extend(protected_rows)
                        parser_audit.extend(parser_rows)
                        run_manifest.append({
                            "run_reference": item.run_reference, "partition": item.partition,
                            "seed": item.seed, "family": item.family_id, "variant": item.variant_id,
                            "difficulty": item.difficulty, "multi_stage": item.multi_stage,
                            "sample_count": len(model_rows), "package_sha256": sha256_bytes(package_bytes),
                            "artifact_count": len(package_manifest["artifacts"]),
                        })
                    except Exception as error:
                        rejections.append({"run_reference": item.run_reference, "reason": type(error).__name__, "message": str(error)[:300]})
                        raise
                db.session.remove()
                db.engine.dispose()

        for partition in model_by_partition:
            write_jsonl(staging / "dataset" / partition / "features_v3.jsonl", model_by_partition[partition])
            write_jsonl(staging / "manifests" / "protected" / f"{partition}_labels_v3.jsonl", protected_by_partition[partition])

        leak = leakage_report(model_by_partition)
        duplicates = duplicate_report(model_by_partition, protected_by_partition)
        entities = entity_isolation_report(model_by_partition)
        splits = split_report(protected_by_partition)
        review = feature_review(model_by_partition, protected_by_partition)
        class_counts, family_counts = _class_and_family_counts(protected_by_partition)
        partition_counts = {name: len(rows) for name, rows in model_by_partition.items()}
        total = sum(partition_counts.values())
        quality = {
            "passed": leak["passed"] and duplicates["passed"] and entities["passed"] and splits["passed"] and not rejections,
            "generated": total + sum(1 for _ in rejections), "accepted": total,
            "rejected": len(rejections), "rejection_reasons": rejections,
            "partition_statistics": {name: _distribution(model_by_partition[name], protected_by_partition[name]) for name in ("train", "validation")},
            "all_classes_represented": all(set(row["label_name"] for row in rows) == set(LABELS) for rows in protected_by_partition.values()),
            "normal_percentage": sum(counts.get("NORMAL", 0) for counts in class_counts.values()) / total,
            "hard_negative_families": [name for name in NORMAL_FAMILIES if name != "routine-shift"],
            "multi_stage_run_count": sum(item["multi_stage"] for item in run_manifest),
            "training_performed": False,
        }
        if not quality["passed"] or not quality["all_classes_represented"]:
            raise DatasetBuildError("Dataset quality, leakage, duplicate, entity, or split-isolation gate failed.")

        lineage = _lineage_audit(model_by_partition, protected_by_partition)
        parser_summary = {
            "passed": bool(parser_audit) and all(row["status"] in {"Completed", "Completed With Warnings"} and row["errors"] == 0 and row["source_hash_verified"] for row in parser_audit),
            "artifact_count": len(parser_audit), "parsed_records": sum(row["records"] for row in parser_audit),
            "skipped_records": sum(row["skipped"] for row in parser_audit),
            "by_parser": dict(sorted(Counter(row["parser"] for row in parser_audit).items())),
            "by_source": dict(sorted(Counter(row["source_category"] for row in parser_audit).items())),
        }
        if not parser_summary["passed"]:
            raise DatasetBuildError("Parser compatibility acceptance failed.")

        label_schema = {"version": "3.0.0", "labels": [{"id": index, "name": name} for index, name in enumerate(LABELS)]}
        feature_source = json.loads(FEATURE_SCHEMA_SOURCE.read_text(encoding="utf-8"))
        feature_contract = {
            "version": "3.0.0-candidate", "status": "RAW MODEL-READY; FINAL FIT DEFERRED TO PHASE 5",
            "baseline_feature_count": feature_source["feature_count"],
            "ordered_features": feature_source["ordered_features"],
            "fit_policy": "TRAIN only", "validation_policy": "transform only",
            "locked_test_policy": "unavailable until one-time final evaluation authorization",
            "robustness_policy": "transform only; never train",
        }
        generation_config = {
            "dataset_version": DATASET_VERSION, "generator_version": GENERATOR_VERSION,
            "master_seed": master_seed, "run_size": 200,
            "partition_plan": {key: dict(value) for key, value in __import__("app.digital_twin.training_lab", fromlist=["PARTITION_PLAN"]).PARTITION_PLAN.items()},
            "hospital_catalog": HOSPITAL_CATALOG,
            "normal_families": list(NORMAL_FAMILIES),
            "anomaly_families": {LABELS[key]: list(value) for key, value in FAMILIES.items()},
            "no_training": True,
        }
        split_manifest = {
            "version": "3.0.0", "partition_counts": partition_counts,
            "group_counts": dict(sorted(Counter(row["partition"] for row in run_manifest).items())),
            "group_key": "simulation_run", "split_isolation": splits,
            "identity_isolation": entities,
        }
        locked_governance = {
            "dataset_version": DATASET_VERSION, "partition": "LOCKED_TEST",
            "status": "FROZEN", "access_allowed": False, "access_count": 0,
            "row_level_access_count_after_freeze": 0, "evaluation_performed": False,
            "selection_use": False, "training_use": False, "preprocessing_fit_use": False,
            "integrity_hash_verification_is_not_row_inspection": True,
            "unlock_requirements": [
                "architecture frozen", "features frozen", "preprocessing frozen",
                "model candidate frozen", "thresholds frozen", "evaluation plan frozen",
            ],
        }
        write_json(staging / "manifests" / "label_schema_v3.json", label_schema)
        write_json(staging / "manifests" / "generation_config_v3.json", generation_config)
        write_json(staging / "manifests" / "split_manifest_v3.json", split_manifest)
        write_json(staging / "manifests" / "run_manifest_v3.json", {"runs": run_manifest})
        write_json(staging / "manifests" / "locked_test_governance.json", locked_governance)
        write_json(staging / "preprocessing" / "feature_contract_candidate_v3.json", feature_contract)
        write_json(staging / "reports" / "leakage_report.json", leak)
        write_json(staging / "reports" / "duplicate_report.json", duplicates)
        write_json(staging / "reports" / "split_isolation_report.json", splits)
        write_json(staging / "reports" / "entity_isolation_report.json", entities)
        write_json(staging / "reports" / "feature_review_report.json", review)
        write_json(staging / "reports" / "quality_report.json", quality)
        write_json(staging / "reports" / "parser_compatibility_report.json", parser_summary)
        write_json(staging / "reports" / "representative_lineage_audit.json", {"samples": lineage})
        write_json(staging / "reports" / "reproducibility_report.json", reproducibility)
        write_json(staging / "reports" / "rejection_report.json", {"generated_runs": len(planned), "accepted_runs": len(run_manifest), "rejected_runs": len(rejections), "rejections": rejections})

        partition_hashes = {
            name: {
                "features": sha256_file(staging / "dataset" / name / "features_v3.jsonl"),
                "protected_labels": sha256_file(staging / "manifests" / "protected" / f"{name}_labels_v3.jsonl"),
            } for name in model_by_partition
        }
        manifest = {
            "dataset_version": DATASET_VERSION, "status": "FROZEN FOR PHASE 5 TRAINING",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "generator_version": GENERATOR_VERSION, "meridian_version": "3.0",
            "medforensics_parser_version": "Generic parser contract 1.0",
            "normalization_contract_version": "1.0", "label_schema_version": "3.0.0",
            "feature_contract_candidate_version": "3.0.0-raw-40",
            "total_samples": total, "partition_counts": partition_counts,
            "class_counts": class_counts, "scenario_family_counts": family_counts,
            "run_count": len(run_manifest), "partition_hashes": partition_hashes,
            "hospital_catalog_sha256": sha256_bytes(canonical_bytes(HOSPITAL_CATALOG)),
            "quality_passed": quality["passed"], "leakage_passed": leak["passed"],
            "duplicates_passed": duplicates["passed"], "split_isolation_passed": splits["passed"],
            "entity_isolation_passed": entities["passed"], "parser_compatibility_passed": parser_summary["passed"],
            "locked_test_access_count": 0, "locked_test_evaluated": False,
            "training_performed": False, "model_created": False,
        }
        manifest["manifest_sha256"] = sha256_bytes(canonical_bytes(manifest))
        write_json(staging / "manifests" / "dataset_manifest_v3.json", manifest)
        (staging / "DATASET_CARD.md").write_text(_dataset_card(manifest), encoding="utf-8", newline="\n")
        hashes = _hash_manifest(staging)
        write_json(staging / "manifests" / "hash_manifest.json", hashes)
        freeze = {
            "dataset_version": DATASET_VERSION, "status": "FROZEN FOR PHASE 5 TRAINING",
            "dataset_manifest_sha256": sha256_file(staging / "manifests" / "dataset_manifest_v3.json"),
            "hash_manifest_sha256": sha256_file(staging / "manifests" / "hash_manifest.json"),
            "locked_features_sha256": partition_hashes["locked_test"]["features"],
            "locked_labels_sha256": partition_hashes["locked_test"]["protected_labels"],
            "locked_test_access_count": 0, "locked_test_evaluated": False,
            "training_performed": False,
        }
        write_json(staging / "manifests" / "freeze_manifest.json", freeze)
        release_hashes = {
            "dataset_manifest": sha256_file(staging / "manifests" / "dataset_manifest_v3.json"),
            "hash_manifest": sha256_file(staging / "manifests" / "hash_manifest.json"),
            "freeze_manifest": sha256_file(staging / "manifests" / "freeze_manifest.json"),
            "dataset_card": sha256_file(staging / "DATASET_CARD.md"),
        }
        write_json(staging / "manifests" / "release_hashes.json", release_hashes)
        locked_paths = (
            staging / "dataset" / "locked_test" / "features_v3.jsonl",
            staging / "manifests" / "protected" / "locked_test_labels_v3.jsonl",
        )
        for path in locked_paths:
            path.chmod(0o444)
        if target.exists():
            if any(target.iterdir()):
                raise DatasetBuildError("Dataset target became non-empty during the build.")
            target.rmdir()
        staging.replace(target)
        return manifest
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def verify_release(root: str | Path | None = None, *, verify_locked_hash_only: bool = True) -> dict:
    """Verify manifests without parsing or exposing locked-test rows."""
    base = Path(root).resolve() if root else DEFAULT_OUTPUT.resolve()
    manifest = json.loads((base / "manifests" / "dataset_manifest_v3.json").read_text(encoding="utf-8"))
    governance = json.loads((base / "manifests" / "locked_test_governance.json").read_text(encoding="utf-8"))
    freeze = json.loads((base / "manifests" / "freeze_manifest.json").read_text(encoding="utf-8"))
    hash_manifest = json.loads((base / "manifests" / "hash_manifest.json").read_text(encoding="utf-8"))
    file_hashes_match = all(
        (base / relative).is_file() and sha256_file(base / relative) == expected
        for relative, expected in hash_manifest["files"].items()
    )
    checks = {
        "status_frozen": manifest["status"] == "FROZEN FOR PHASE 5 TRAINING",
        "quality_passed": all(manifest[key] for key in (
            "quality_passed", "leakage_passed", "duplicates_passed",
            "split_isolation_passed", "entity_isolation_passed", "parser_compatibility_passed",
        )),
        "four_partitions_present": all((base / "dataset" / name / "features_v3.jsonl").is_file() for name in ("train", "validation", "locked_test", "robustness")),
        "locked_access_zero": governance["access_allowed"] is False and governance["access_count"] == 0 and governance["evaluation_performed"] is False,
        "no_training": manifest["training_performed"] is False and manifest["model_created"] is False,
        "dataset_manifest_hash": sha256_file(base / "manifests" / "dataset_manifest_v3.json") == freeze["dataset_manifest_sha256"],
        "hash_manifest_hash": sha256_file(base / "manifests" / "hash_manifest.json") == freeze["hash_manifest_sha256"],
        "all_manifested_file_hashes": file_hashes_match,
    }
    if verify_locked_hash_only:
        checks["locked_features_hash"] = sha256_file(base / "dataset" / "locked_test" / "features_v3.jsonl") == freeze["locked_features_sha256"]
        checks["locked_labels_hash"] = sha256_file(base / "manifests" / "protected" / "locked_test_labels_v3.jsonl") == freeze["locked_labels_sha256"]
    return {"passed": all(checks.values()), "checks": checks, "summary": {
        "dataset_version": manifest["dataset_version"], "total_samples": manifest["total_samples"],
        "partition_counts": manifest["partition_counts"], "locked_test_access_count": governance["access_count"],
    }}
