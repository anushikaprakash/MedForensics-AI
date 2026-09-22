"""Governed Phase 5 input loader for Dataset v3 development partitions.

This module cannot unlock or evaluate LOCKED_TEST.  Phase 5 must implement the
separate one-time final-candidate governance protocol before any such access.
"""

from __future__ import annotations

import json
from pathlib import Path


V3_ROOT = Path(__file__).resolve().parent / "release_candidate"
ALLOWED_DEVELOPMENT_PARTITIONS = frozenset({"train", "validation", "robustness"})
FORBIDDEN_PARTITION_ALIASES = frozenset({"locked_test", "locked", "test", "final_test", "holdout", "all", "full"})


class LockedPartitionError(PermissionError):
    """Raised when ordinary development code requests the frozen partition."""


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_development_partition(partition: str, root: str | Path | None = None) -> tuple[list[dict], list[dict]]:
    """Load model-visible records and protected targets for an allowed split.

    No preprocessing is fitted here.  Phase 5 must fit candidate preprocessing
    on TRAIN only and transform every other development partition without refit.
    """
    name = str(partition).strip().lower()
    if name in FORBIDDEN_PARTITION_ALIASES:
        raise LockedPartitionError("LOCKED_TEST and aggregate/test aliases are frozen and unavailable to development loaders.")
    if name not in ALLOWED_DEVELOPMENT_PARTITIONS:
        raise ValueError("Partition must be train, validation, or robustness.")
    base = Path(root).resolve() if root else V3_ROOT
    features = _jsonl(base / "dataset" / name / "features_v3.jsonl")
    labels = _jsonl(base / "manifests" / "protected" / f"{name}_labels_v3.jsonl")
    if len(features) != len(labels):
        raise ValueError("Feature and protected-target counts do not match.")
    if any(left.get("sample_id") != right.get("sample_id") for left, right in zip(features, labels)):
        raise ValueError("Feature and protected-target ordering does not match.")
    return features, labels


def locked_test_status(root: str | Path | None = None) -> dict:
    """Return governance metadata only; never open locked-test rows."""
    base = Path(root).resolve() if root else V3_ROOT
    return json.loads((base / "manifests" / "locked_test_governance.json").read_text(encoding="utf-8"))
