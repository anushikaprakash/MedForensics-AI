"""Leakage-resistant synthetic sequence dataset v4 builder and governed loaders."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from .contracts import EVENT_TYPES, FEATURE_COUNT, INPUT_FEATURES, LABELS, SEQUENCE_LENGTH

PARTITIONS = ("train_v4", "validation_v4", "robustness_v4", "locked_test_v4")
PARTITION_COUNTS = {
    "train_v4": 1400,
    "validation_v4": 420,
    "robustness_v4": 280,
    "locked_test_v4": 420,
}
PARTITION_SEEDS = {
    "train_v4": 440101,
    "validation_v4": 440202,
    "robustness_v4": 440303,
    "locked_test_v4": 440404,
}


@dataclass(frozen=True)
class SequencePartition:
    features: np.ndarray
    mask: np.ndarray
    labels: np.ndarray
    correlation: np.ndarray
    membership: np.ndarray
    metadata: list[dict[str, Any]]


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _sample_sequence(rng: np.random.Generator, label: int, partition: str, index: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, int, dict[str, Any]]:
    length = int(rng.integers(10, SEQUENCE_LENGTH + 1))
    values = rng.normal(0.0, 0.055, (SEQUENCE_LENGTH, FEATURE_COUNT))
    values[:, :41] = np.clip(values[:, :41] + 0.12, 0.0, 1.0)
    mask = np.zeros(SEQUENCE_LENGTH, dtype=np.float64)
    mask[:length] = 1.0
    membership = np.zeros(SEQUENCE_LENGTH, dtype=np.float64)

    # V4-only safe event-type representation. Dataset origin is never present.
    type_start = 42
    values[:length, type_start + 6] = 1.0
    values[:length, 41] = np.log1p(rng.uniform(30.0, 420.0, length)) / np.log1p(900.0)

    difficulty = "hard_negative" if label == 0 and index % 4 == 0 else "standard"
    correlation = 0
    if label == 0:
        # Legitimate sequences contain isolated suspicious-looking actions but
        # lack repeated close-timing and shared-context evidence.
        if difficulty == "hard_negative":
            event = int(rng.integers(1, max(2, length - 1)))
            pseudo = int(rng.integers(1, 7))
            channel = (pseudo - 1) * 6
            values[event, channel:channel + 3] += rng.uniform(0.55, 0.78)
            values[event, type_start:type_start + len(EVENT_TYPES)] = 0.0
            values[event, type_start + (pseudo - 1)] = 1.0
            values[event, -4:] = 0.0
            values[event, 41] = np.log1p(rng.uniform(120.0, 600.0)) / np.log1p(900.0)
    else:
        segment_length = int(rng.integers(4, min(10, length) + 1))
        start = int(rng.integers(0, length - segment_length + 1))
        stop = start + segment_length
        membership[start:stop] = 1.0
        channel = (label - 1) * 6
        ramp = np.linspace(0.60, 0.96, segment_length)[:, None]
        values[start:stop, channel:channel + 4] += ramp
        values[start:stop, type_start:type_start + len(EVENT_TYPES)] = 0.0
        values[start:stop, type_start + (label - 1)] = 1.0
        values[start:stop, 41] = np.log1p(rng.uniform(2.0, 40.0, segment_length)) / np.log1p(900.0)
        values[start:stop, -4:] = rng.uniform(0.82, 1.0, (segment_length, 4))
        correlation = 2
        if index % 5 == 0:
            # Partial chains provide the middle correlation state without
            # changing the seven-class activity label.
            membership[stop - 1] = 0.5
            values[start:stop, -4:] *= 0.62
            correlation = 1

        # Class-specific temporal transitions, never protected run identifiers.
        if label == 1 and segment_length >= 4:
            values[start:stop - 1, 0] += 0.35
            values[stop - 1, 1] += 0.65
        elif label == 2:
            values[start:stop, 7] += np.linspace(0.1, 0.7, segment_length)
        elif label == 3:
            values[start:stop, 13] += np.linspace(0.15, 0.8, segment_length)
        elif label == 4:
            values[start:stop, 19] += np.linspace(0.2, 0.9, segment_length)
        elif label == 5:
            values[start:stop, 25] += 0.55
        elif label == 6:
            values[start:stop, 31] += np.linspace(0.25, 0.95, segment_length)

    values[length:] = 0.0
    values = np.clip(values, 0.0, 1.0)
    prefix = partition.upper().replace("_V4", "")
    metadata = {
        "sequence_id": f"{prefix}-SEQ-{index + 1:05d}",
        "scenario_group": f"{prefix}-SCENARIO-{index + 1:05d}",
        "run_group": f"{prefix}-RUN-{index + 1:05d}",
        "actor": f"{prefix}-USER-{index + 1:05d}",
        "host": f"{prefix}-HOST-{index + 1:05d}",
        "source": f"{prefix}-SRC-{index + 1:05d}",
        "session": f"{prefix}-SESSION-{index + 1:05d}",
        "length": length,
        "difficulty": difficulty,
    }
    return values, mask, membership, correlation, metadata


def generate_partition(partition: str) -> SequencePartition:
    if partition not in PARTITIONS:
        raise ValueError(f"unknown v4 partition: {partition}")
    count = PARTITION_COUNTS[partition]
    rng = np.random.default_rng(PARTITION_SEEDS[partition])
    labels = np.arange(count, dtype=np.int64) % len(LABELS)
    rng.shuffle(labels)
    features = np.zeros((count, SEQUENCE_LENGTH, FEATURE_COUNT), dtype=np.float32)
    masks = np.zeros((count, SEQUENCE_LENGTH), dtype=np.float32)
    memberships = np.zeros((count, SEQUENCE_LENGTH), dtype=np.float32)
    correlation = np.zeros(count, dtype=np.int64)
    metadata: list[dict[str, Any]] = []
    for index, label in enumerate(labels.tolist()):
        feature, mask, member, corr, meta = _sample_sequence(rng, label, partition, index)
        features[index] = feature
        masks[index] = mask
        memberships[index] = member
        correlation[index] = corr
        metadata.append(meta)
    return SequencePartition(features, masks, labels, correlation, memberships, metadata)


def build_dataset(root: str | Path) -> dict[str, Any]:
    target = Path(root)
    target.mkdir(parents=True, exist_ok=True)
    protected = target / "protected"
    protected.mkdir(exist_ok=True)
    files: dict[str, str] = {}
    manifest_partitions: dict[str, Any] = {}
    all_metadata: dict[str, list[dict[str, Any]]] = {}
    for partition in PARTITIONS:
        data = generate_partition(partition)
        all_metadata[partition] = data.metadata
        public_path = target / f"{partition}.npz"
        # Locked labels are stored separately and are not present in the public
        # feature archive used by development code.
        if partition == "locked_test_v4":
            np.savez_compressed(public_path, features=data.features, mask=data.mask)
            truth_path = protected / "locked_test_v4_truth.npz"
            np.savez_compressed(
                truth_path,
                labels=data.labels,
                correlation=data.correlation,
                membership=data.membership,
            )
            files[str(truth_path.relative_to(target))] = _sha256(truth_path)
        else:
            np.savez_compressed(
                public_path,
                features=data.features,
                mask=data.mask,
                labels=data.labels,
                correlation=data.correlation,
                membership=data.membership,
            )
        files[public_path.name] = _sha256(public_path)
        manifest_partitions[partition] = {
            "sequence_count": int(data.features.shape[0]),
            "event_count": int(data.mask.sum()),
            "seed": PARTITION_SEEDS[partition],
            "feature_archive": public_path.name,
            "labels_protected": partition == "locked_test_v4",
        }

    metadata_path = target / "group_metadata.json"
    metadata_path.write_bytes(_json_bytes(all_metadata))
    files[metadata_path.name] = _sha256(metadata_path)
    governance = {
        "partition": "LOCKED_TEST_V4",
        "status": "SEALED",
        "access_count": 0,
        "evaluation_count": 0,
        "used_for_selection": False,
        "post_test_tuning": "PROHIBITED",
    }
    governance_path = target / "locked_test_governance.json"
    governance_path.write_bytes(_json_bytes(governance))
    files[governance_path.name] = _sha256(governance_path)
    manifest = {
        "dataset": "MFAI Sequence Dataset v4.0.0",
        "feature_count": FEATURE_COUNT,
        "feature_order": list(INPUT_FEATURES),
        "sequence_length": SEQUENCE_LENGTH,
        "partitions": manifest_partitions,
        "isolation": "independent scenario/run/actor/host/source/session namespaces per partition",
        "model_visible_source_identity": False,
        "files": files,
    }
    manifest_path = target / "dataset_manifest_v4.json"
    manifest_path.write_bytes(_json_bytes(manifest))
    return manifest


def load_development(root: str | Path, partition: str) -> SequencePartition:
    if partition not in {"train_v4", "validation_v4", "robustness_v4"}:
        raise PermissionError("development loaders cannot access LOCKED_TEST_V4")
    target = Path(root)
    arrays = np.load(target / f"{partition}.npz")
    metadata = json.loads((target / "group_metadata.json").read_text(encoding="utf-8"))[partition]
    return SequencePartition(
        arrays["features"], arrays["mask"], arrays["labels"], arrays["correlation"], arrays["membership"], metadata
    )


def audit_no_leakage(root: str | Path) -> dict[str, Any]:
    metadata = json.loads((Path(root) / "group_metadata.json").read_text(encoding="utf-8"))
    keys = ("scenario_group", "run_group", "actor", "host", "source", "session")
    overlaps: dict[str, dict[str, int]] = {}
    for left_index, left in enumerate(PARTITIONS):
        for right in PARTITIONS[left_index + 1:]:
            pair = f"{left}__{right}"
            overlaps[pair] = {}
            for key in keys:
                a = {row[key] for row in metadata[left]}
                b = {row[key] for row in metadata[right]}
                overlaps[pair][key] = len(a & b)
    passed = all(value == 0 for pair in overlaps.values() for value in pair.values())
    return {
        "passed": passed,
        "overlaps": overlaps,
        "model_feature_names": list(INPUT_FEATURES),
        "source_identity_feature_present": any("dataset" in name or "origin" in name for name in INPUT_FEATURES),
    }
