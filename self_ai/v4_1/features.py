"""Domain-invariant V4.1 feature projection and sequence summaries."""

from __future__ import annotations

import numpy as np

from self_ai.v3.feature_contract import COUNT_FEATURES

from .contracts import ACTIVE_FEATURES, ACTIVE_INDICES, FEATURE_COUNT


def project_v4_tensor(features: np.ndarray) -> np.ndarray:
    """Select the V4.1 behavior contract and enforce its bounded semantics."""
    values = np.asarray(features, dtype=np.float64)
    if values.ndim not in {2, 3} or values.shape[-1] != 53:
        raise ValueError("V4.1 projection requires a [..., 53] V4 event tensor")
    projected = values[..., ACTIVE_INDICES].copy()
    if not np.isfinite(projected).all():
        raise ValueError("V4.1 feature input must be finite")
    # Temporal counts use one fixed, source-independent semantic scale: zero
    # remains zero, 32 or more prior events maps to one.  This avoids both the
    # raw-scale mismatch that broke V4 and a fitted Meridian-only normalizer.
    for column, name in enumerate(ACTIVE_FEATURES):
        if name in COUNT_FEATURES:
            projected[..., column] = np.log1p(np.maximum(projected[..., column], 0.0)) / np.log1p(32.0)
    return np.clip(projected, 0.0, 1.0).astype(np.float32)


def sequence_summary(features: np.ndarray, mask: np.ndarray) -> np.ndarray:
    values = np.asarray(features, dtype=np.float64)
    active = np.asarray(mask, dtype=np.float64)
    if values.ndim != 3 or values.shape[:2] != active.shape or values.shape[2] != FEATURE_COUNT:
        raise ValueError(f"V4.1 summaries require [batch, time, {FEATURE_COUNT}] features and a matching mask")
    denominator = np.maximum(active.sum(axis=1, keepdims=True), 1.0)
    mean = np.sum(values * active[:, :, None], axis=1) / denominator
    maximum = np.max(np.where(active[:, :, None] > 0, values, -np.inf), axis=1)
    maximum[~np.isfinite(maximum)] = 0.0
    length = (active.sum(axis=1, keepdims=True) / active.shape[1]).astype(np.float64)
    return np.concatenate([mean, maximum, length], axis=1)


def contract() -> dict:
    return {
        "feature_count": FEATURE_COUNT,
        "ordered_features": list(ACTIVE_FEATURES),
        "source_width": 53,
        "projection": "fixed named-feature selection from V4 tensor",
        "normalization": "fixed log1p(count)/log1p(32) for selected temporal counts, then semantic clipping to [0,1]; no fitted source-specific or Meridian-only scaling",
        "missing_policy": "adapter emits explicit zero/default; non-finite input fails closed",
        "dataset_source_feature": False,
    }
