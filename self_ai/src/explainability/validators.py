"""Shared strict validators for read-only Phase 12 operations."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json_hash(value) -> str:
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def read_json_object(path: str | Path) -> dict:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"could not read JSON object: {path}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def validated_inputs(inputs, width: int) -> tuple[np.ndarray, bool]:
    try:
        raw = np.asarray(inputs)
    except (TypeError, ValueError) as exc:
        raise ValueError("explanation inputs must be numeric") from exc
    if not np.issubdtype(raw.dtype, np.number) or np.issubdtype(raw.dtype, np.complexfloating):
        raise ValueError("explanation inputs must be real numeric values")
    single = raw.ndim == 1
    values = np.array(raw, dtype=np.float64, copy=True)
    if single:
        values = values.reshape(1, -1)
    if values.ndim != 2 or values.shape[0] < 1 or values.shape[1] != width:
        raise ValueError(f"explanation inputs must have shape (N, {width}) or ({width},)")
    if not np.isfinite(values).all():
        raise ValueError("explanation inputs must be finite")
    return values, single


def validated_class_ids(class_ids, rows: int, class_count: int) -> np.ndarray:
    if isinstance(class_ids, (int, np.integer)) and not isinstance(class_ids, bool):
        values = np.full(rows, int(class_ids), dtype=np.int64)
    else:
        raw = np.asarray(class_ids)
        if raw.shape != (rows,) or not np.issubdtype(raw.dtype, np.integer):
            raise ValueError("class IDs must be one integer per input row")
        values = np.asarray(raw, dtype=np.int64)
    if (values < 0).any() or (values >= class_count).any():
        raise ValueError("class ID is outside the model output range")
    return values


def parameter_snapshots(network) -> tuple[np.ndarray, ...]:
    return tuple(
        np.array(array, copy=True)
        for parameter in network.parameters
        for array in (parameter.weights, parameter.biases)
    )


def assert_parameters_unchanged(network, snapshots: tuple[np.ndarray, ...]) -> None:
    current = tuple(
        array
        for parameter in network.parameters
        for array in (parameter.weights, parameter.biases)
    )
    if len(current) != len(snapshots) or any(
        not np.array_equal(before, after)
        for before, after in zip(snapshots, current, strict=True)
    ):
        raise RuntimeError("explanation operation modified model parameters")
