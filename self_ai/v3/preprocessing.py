"""TRAIN-only preprocessing for the frozen MFAI-Core v3 contract."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.feature_contract import COUNT_FEATURES, FEATURE_ORDER


def fit(records: list[dict]) -> dict[str, Any]:
    if not records:
        raise ValueError("TRAIN records are required")
    bounds: dict[str, dict[str, float]] = {}
    for name in COUNT_FEATURES:
        values = np.log1p(np.asarray([float(row["features"][name]) for row in records], dtype=np.float64))
        bounds[name] = {"minimum": float(values.min()), "maximum": float(values.max())}
    return {
        "version": "3.0.0", "fitted_on": "TRAIN only", "feature_count": len(FEATURE_ORDER),
        "ordered_features": list(FEATURE_ORDER), "count_transform": "log1p then min-max; inference clipped to [0,1]",
        "count_features": bounds, "passthrough_features": [x for x in FEATURE_ORDER if x not in COUNT_FEATURES],
        "nonfinite_policy": "fail closed", "missing_policy": "feature extraction provides explicit zero/default values",
    }


def transform(records: list[dict], state: dict[str, Any]) -> np.ndarray:
    if state.get("fitted_on") != "TRAIN only" or state.get("ordered_features") != list(FEATURE_ORDER):
        raise ValueError("invalid v3 preprocessing contract")
    matrix = np.asarray([[float(row["features"][name]) for name in FEATURE_ORDER] for row in records], dtype=np.float64)
    for column, name in enumerate(FEATURE_ORDER):
        if name in state["count_features"]:
            values = np.log1p(np.maximum(matrix[:, column], 0.0)); limits = state["count_features"][name]
            width = limits["maximum"] - limits["minimum"]
            matrix[:, column] = np.clip((values - limits["minimum"]) / width, 0.0, 1.0) if width else 0.0
    if matrix.shape != (len(records), len(FEATURE_ORDER)) or not np.isfinite(matrix).all():
        raise ValueError("invalid or non-finite v3 feature matrix")
    return matrix


def save(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")

