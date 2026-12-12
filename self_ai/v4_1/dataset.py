"""Leakage-resistant multi-domain dataset assembly for MFAI-Core v4.1."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any, Iterable

import numpy as np

from self_ai.v3.feature_contract import FEATURE_ORDER, LABELS, build_feature_records
from self_ai.v4.adapters import SequenceEvent, juice_shop_event, lanl_host_event
from self_ai.v4.contracts import SEQUENCE_LENGTH
from self_ai.v4.correlation import build_sequences

from .features import project_v4_tensor


@dataclass(frozen=True)
class V41Partition:
    features: np.ndarray
    raw_features: np.ndarray
    mask: np.ndarray
    labels: np.ndarray
    correlation: np.ndarray
    membership: np.ndarray
    domains: np.ndarray
    sequence_ids: np.ndarray

    def take(self, indices: np.ndarray | list[int]) -> "V41Partition":
        take = np.asarray(indices, dtype=np.int64)
        return V41Partition(
            self.features[take],
            self.raw_features[take],
            self.mask[take],
            self.labels[take],
            self.correlation[take],
            self.membership[take],
            self.domains[take],
            self.sequence_ids[take],
        )


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _event_type(category: str) -> str:
    mapping = {
        "authentication": "AUTHENTICATION",
        "network": "NETWORK",
        "file activity": "FILE_ACTIVITY",
        "medical device": "DEVICE_CONFIGURATION",
        "configuration change": "DEVICE_CONFIGURATION",
        "ehr access": "EHR_ACCESS",
        "system": "SYSTEM_AVAILABILITY",
    }
    return mapping.get(category.lower(), "OTHER")


def _timestamp(value: Any) -> datetime:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def _partition_from_rows(rows: list[dict[str, Any]]) -> V41Partition:
    if not rows:
        raise ValueError("at least one sequence is required")
    raw = np.asarray([row["raw_features"] for row in rows], dtype=np.float32)
    mask = np.asarray([row["mask"] for row in rows], dtype=np.float32)
    return V41Partition(
        project_v4_tensor(raw),
        raw,
        mask,
        np.asarray([row["label"] for row in rows], dtype=np.int64),
        np.asarray([row["correlation"] for row in rows], dtype=np.int64),
        np.asarray([row["membership"] for row in rows], dtype=np.float32),
        np.asarray([row["domain"] for row in rows], dtype="U16"),
        np.asarray([row["sequence_id"] for row in rows], dtype="U96"),
    )


def combine(parts: Iterable[V41Partition]) -> V41Partition:
    values = list(parts)
    if not values:
        raise ValueError("cannot combine zero V4.1 partitions")
    return V41Partition(
        np.concatenate([part.features for part in values]),
        np.concatenate([part.raw_features for part in values]),
        np.concatenate([part.mask for part in values]),
        np.concatenate([part.labels for part in values]),
        np.concatenate([part.correlation for part in values]),
        np.concatenate([part.membership for part in values]),
        np.concatenate([part.domains for part in values]),
        np.concatenate([part.sequence_ids for part in values]),
    )


def _cap_by_class(rows: list[dict[str, Any]], maximum_per_class: int) -> list[dict[str, Any]]:
    by_class: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in sorted(rows, key=lambda item: item["sequence_id"]):
        by_class[int(row["label"])].append(row)
    return [row for label in range(len(LABELS)) for row in by_class[label][:maximum_per_class]]


def load_meridian_sequences(project_root: str | Path, partition: str, *, maximum_per_class: int) -> V41Partition:
    if partition not in {"train", "validation", "locked_test"}:
        raise ValueError(f"unsupported Meridian partition: {partition}")
    root = Path(project_root) / "self_ai" / "v3" / "release_candidate"
    features_path = root / "dataset" / partition / "features_v3.jsonl"
    labels_path = root / "manifests" / "protected" / f"{partition}_labels_v3.jsonl"
    source_rows = _jsonl(features_path)
    truth_rows = _jsonl(labels_path)
    truth_by_id = {row["sample_id"]: row for row in truth_rows}
    if set(truth_by_id) != {row["sample_id"] for row in source_rows}:
        raise ValueError(f"Meridian {partition} features and truth identifiers differ")
    group_keys = [truth_by_id[row["sample_id"]]["group_key"] for row in source_rows]
    records = build_feature_records(source_rows, group_keys)
    record_by_id = {row["sample_id"]: row for row in records}
    source_by_id = {row["sample_id"]: row for row in source_rows}
    grouped: dict[str, list[SequenceEvent]] = defaultdict(list)
    label_by_event: dict[str, int] = {}
    for sample_id, truth in truth_by_id.items():
        source = source_by_id[sample_id]
        observable = source["observable"]
        feature = record_by_id[sample_id]["features"]
        event = SequenceEvent(
            event_id=sample_id,
            timestamp=_timestamp(observable["event_timestamp"]),
            base_features=tuple(float(feature[name]) for name in FEATURE_ORDER),
            event_type=_event_type(str(observable.get("event_category") or "Other")),
            actor=str(observable.get("username") or observable.get("actor") or "") or None,
            host=str(observable.get("hostname") or "") or None,
            source=str(observable.get("ip_address") or "") or None,
            destination=str(observable.get("hostname") or "") or None,
            device=str(observable.get("device_id") or "") or None,
            evidence_id=str(truth.get("source_artifact") or "") or None,
            case_id=str(truth["group_key"]),
            resource=str(observable.get("description") or "") or None,
            provenance={"adapter": "MERIDIAN_V3_REAL_FEATURES"},
        )
        grouped[str(truth["group_key"])].append(event)
        label_by_event[sample_id] = int(truth["label_id"])

    rows: list[dict[str, Any]] = []
    for group_key in sorted(grouped):
        for sequence_index, sequence in enumerate(build_sequences(grouped[group_key])):
            event_labels = [label_by_event[event.event_id] for event in sequence.events]
            anomalous = [label for label in event_labels if label != 0]
            if anomalous:
                counts = Counter(anomalous)
                label = max(counts, key=lambda item: (counts[item], -item))
            else:
                label = 0
            membership = np.zeros(SEQUENCE_LENGTH, dtype=np.float32)
            membership[: len(event_labels)] = np.asarray([float(item != 0) for item in event_labels])
            member_count = int(membership.sum())
            rows.append(
                {
                    "raw_features": sequence.features,
                    "mask": sequence.mask,
                    "label": label,
                    "correlation": 2 if member_count >= 3 else (1 if member_count else 0),
                    "membership": membership,
                    "domain": "MERIDIAN",
                    "sequence_id": f"MERIDIAN-{partition.upper()}-{group_key}-{sequence_index:03d}",
                }
            )
    return _partition_from_rows(_cap_by_class(rows, maximum_per_class))


def _bucket(value: str | None) -> int:
    return int.from_bytes(sha256((value or "<missing>").encode("utf-8")).digest()[:4], "big") % 100


def load_lanl_sequences(
    source_path: str | Path,
    *,
    domain_partition: str,
    bucket_start: int,
    bucket_stop: int,
    maximum_sequences: int,
) -> V41Partition:
    source = Path(source_path)
    successful_ids = {4624, 4634, 4647, 4768, 4769, 4770, 4776}
    events = []
    with source.open("r", encoding="utf-8", errors="ignore") as handle:
        for index, line in enumerate(handle):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            event_id = int(record.get("EventID") or 0)
            status = str(record.get("Status") or "0x0").lower()
            if event_id not in successful_ids or status not in {"", "0x0"}:
                continue
            event = lanl_host_event(record, index, evidence_id=f"LANL-{domain_partition}")
            if not (bucket_start <= _bucket(event.actor) < bucket_stop):
                continue
            if not (bucket_start <= _bucket(event.host) < bucket_stop):
                continue
            events.append(event)
    rows = []
    for index, sequence in enumerate(build_sequences(events)[:maximum_sequences]):
        rows.append(
            {
                "raw_features": sequence.features,
                "mask": sequence.mask,
                "label": 0,
                "correlation": 0,
                "membership": np.zeros(SEQUENCE_LENGTH, dtype=np.float32),
                "domain": "LANL",
                "sequence_id": f"LANL-{domain_partition}-{index + 1:05d}",
            }
        )
    return _partition_from_rows(rows)


def _juice_session_number(session_id: str) -> int:
    match = re.search(r"-(\d{3})$", session_id)
    if not match:
        raise ValueError(f"unexpected V4.1 Juice Shop session id: {session_id}")
    return int(match.group(1))


def prepare_juice_split_files(capture_path: str | Path, development_path: str | Path, final_path: str | Path) -> dict[str, Any]:
    """Mechanically seal session IDs 49-60 without using their telemetry."""
    capture = Path(capture_path)
    development = Path(development_path)
    final = Path(final_path)
    development.parent.mkdir(parents=True, exist_ok=True)
    final.parent.mkdir(parents=True, exist_ok=True)
    development_lines = []
    final_lines = []
    for line in capture.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        # Parsing only the stable session key is a split operation, not model
        # development or inspection of final-holdout behavior.
        session_id = str(json.loads(line)["session_id"])
        (final_lines if _juice_session_number(session_id) >= 49 else development_lines).append(line)
    development.write_text("\n".join(development_lines) + "\n", encoding="utf-8", newline="\n")
    final.write_text("\n".join(final_lines) + "\n", encoding="utf-8", newline="\n")
    return {
        "capture_sha256": _sha256(capture),
        "development_sha256": _sha256(development),
        "final_holdout_sha256": _sha256(final),
        "split_rule": "session numeric suffix 001-036 train, 037-048 validation, 049-060 final; both behavior strata",
    }


def load_juice_sequences(source_path: str | Path, *, partition: str) -> V41Partition:
    if partition not in {"train", "validation", "final"}:
        raise ValueError(f"unsupported Juice Shop partition: {partition}")
    records = _jsonl(Path(source_path))
    by_session: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        number = _juice_session_number(str(record["session_id"]))
        include = (
            partition == "train" and number <= 36
            or partition == "validation" and 37 <= number <= 48
            or partition == "final" and number >= 49
        )
        if include:
            by_session[str(record["session_id"])].append(record)
    rows = []
    for session_id in sorted(by_session):
        session_records = sorted(by_session[session_id], key=lambda row: int(row["ordinal_in_session"]))
        events = [juice_shop_event(row, index, evidence_id=f"JUICE-V41-{partition.upper()}") for index, row in enumerate(session_records)]
        sequences = build_sequences(events)
        if len(sequences) != 1:
            raise ValueError(f"Juice Shop session {session_id} did not remain one temporal sequence")
        expected = str(session_records[0]["expected_behavior"])
        profile = str(session_records[0]["behavior_profile"])
        suspicious = expected != "NORMAL"
        label = 1 if profile == "repeated_failed_login" else (2 if suspicious else 0)
        membership = np.zeros(SEQUENCE_LENGTH, dtype=np.float32)
        if suspicious:
            membership[1 : len(events)] = 1.0
        rows.append(
            {
                "raw_features": sequences[0].features,
                "mask": sequences[0].mask,
                "label": label,
                "correlation": 2 if suspicious else 0,
                "membership": membership,
                "domain": "JUICE",
                "sequence_id": session_id,
            }
        )
    return _partition_from_rows(rows)


def _save_partition(path: Path, partition: V41Partition) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        features=partition.features,
        raw_features=partition.raw_features,
        mask=partition.mask,
        labels=partition.labels,
        correlation=partition.correlation,
        membership=partition.membership,
        domains=partition.domains,
        sequence_ids=partition.sequence_ids,
    )


def load_saved(path: str | Path) -> V41Partition:
    arrays = np.load(Path(path))
    return V41Partition(*(arrays[name] for name in (
        "features", "raw_features", "mask", "labels", "correlation", "membership", "domains", "sequence_ids"
    )))


def build_development(project_root: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    v41 = root / "self_ai" / "v4_1"
    evidence = root / "research_evidence" / "mfai_v4_1_external"
    source = evidence / "source"
    capture = source / "juice_shop_v4_1_sessions.jsonl"
    juice_development = source / "juice_shop_v4_1_development.jsonl"
    juice_final = source / "protected" / "juice_shop_v4_1_final_holdout.jsonl"
    split = prepare_juice_split_files(capture, juice_development, juice_final)

    meridian_train = load_meridian_sequences(root, "train", maximum_per_class=260)
    meridian_validation = load_meridian_sequences(root, "validation", maximum_per_class=70)
    lanl_train = load_lanl_sequences(
        root / "research_evidence" / "mfai_v4_external" / "lanl_wls_day01_prefix.jsonl.part",
        domain_partition="TRAIN-DAY01",
        bucket_start=0,
        bucket_stop=60,
        maximum_sequences=220,
    )
    lanl_validation = load_lanl_sequences(
        source / "lanl_wls_day02_prefix.jsonl.part",
        domain_partition="VALIDATION-DAY02",
        bucket_start=60,
        bucket_stop=80,
        maximum_sequences=90,
    )
    juice_train = load_juice_sequences(juice_development, partition="train")
    juice_validation = load_juice_sequences(juice_development, partition="validation")
    train = combine((meridian_train, lanl_train, juice_train))
    validation = combine((meridian_validation, lanl_validation, juice_validation))
    _save_partition(v41 / "dataset" / "train_v4_1.npz", train)
    _save_partition(v41 / "dataset" / "validation_v4_1.npz", validation)

    internal = load_meridian_sequences(root, "locked_test", maximum_per_class=70)
    internal_public = v41 / "dataset" / "internal_locked_v4_1.npz"
    internal_truth = v41 / "dataset" / "protected" / "internal_locked_v4_1_truth.npz"
    internal_truth.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        internal_public,
        features=internal.features,
        raw_features=internal.raw_features,
        mask=internal.mask,
        domains=internal.domains,
        sequence_ids=internal.sequence_ids,
    )
    np.savez_compressed(
        internal_truth,
        labels=internal.labels,
        correlation=internal.correlation,
        membership=internal.membership,
    )
    governance = {
        "status": "SEALED",
        "access_count": 0,
        "evaluation_count": 0,
        "used_for_selection": False,
        "post_holdout_tuning": "PROHIBITED",
        "lanl_final_source": "lanl_wls_day03_final_holdout.jsonl.part",
        "lanl_final_source_sha256": _sha256(source / "lanl_wls_day03_final_holdout.jsonl.part"),
        "juice_final_source": str(juice_final.relative_to(root)).replace("\\", "/"),
        "juice_final_source_sha256": _sha256(juice_final),
        "internal_locked_note": "Historical V3 locked partition; never used for V4.1 selection and evaluated after freeze.",
    }
    governance_path = v41 / "dataset" / "final_holdout_governance.json"
    governance_path.write_text(json.dumps(governance, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def counts(part: V41Partition) -> dict[str, Any]:
        return {
            "sequences": int(part.labels.size),
            "events": int(part.mask.sum()),
            "classes": {LABELS[index]: int(np.sum(part.labels == index)) for index in range(len(LABELS))},
        }

    manifest = {
        "version": "4.1.0-research",
        "split_strategy": {
            "LANL": "separate day/time blocks plus disjoint SHA-256 actor and host bucket cohorts",
            "JUICE": split["split_rule"],
            "MERIDIAN": "pre-existing simulation-run partitions with identity isolation",
        },
        "train": {
            "combined": counts(train),
            "MERIDIAN": counts(meridian_train),
            "LANL": counts(lanl_train),
            "JUICE": counts(juice_train),
        },
        "validation": {
            "combined": counts(validation),
            "MERIDIAN": counts(meridian_validation),
            "LANL": counts(lanl_validation),
            "JUICE": counts(juice_validation),
        },
        "sealed": {"MERIDIAN_INTERNAL": counts(internal), "LANL_FINAL": "unopened", "JUICE_FINAL": "unopened"},
        "source_hashes": split,
        "dataset_source_feature": False,
    }
    manifest_path = v41 / "dataset" / "dataset_manifest_v4_1.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def load_final_external(project_root: str | Path) -> tuple[V41Partition, V41Partition]:
    """Open final sources only from the one-time post-freeze evaluator."""
    root = Path(project_root)
    source = root / "research_evidence" / "mfai_v4_1_external" / "source"
    lanl = load_lanl_sequences(
        source / "lanl_wls_day03_final_holdout.jsonl.part",
        domain_partition="FINAL-DAY03",
        bucket_start=80,
        bucket_stop=100,
        maximum_sequences=90,
    )
    juice = load_juice_sequences(source / "protected" / "juice_shop_v4_1_final_holdout.jsonl", partition="final")
    return lanl, juice
