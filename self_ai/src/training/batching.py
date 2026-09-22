"""Deterministic, alignment-preserving mini-batch generation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .exceptions import TrainingDataError


@dataclass(frozen=True, slots=True)
class MiniBatch:
    X: np.ndarray
    y: np.ndarray
    sample_ids: np.ndarray
    indices: np.ndarray


def epoch_permutation(sample_count: int, *, shuffle_seed: int, epoch: int) -> np.ndarray:
    """Return default_rng(shuffle_seed + epoch - 1).permutation(N)."""
    if isinstance(sample_count, bool) or not isinstance(sample_count, int) or sample_count < 1:
        raise TrainingDataError("sample_count must be a positive integer")
    if isinstance(shuffle_seed, bool) or not isinstance(shuffle_seed, int) or shuffle_seed < 0:
        raise TrainingDataError("shuffle_seed must be a non-negative integer")
    if isinstance(epoch, bool) or not isinstance(epoch, int) or epoch < 1:
        raise TrainingDataError("epoch must be a positive integer")
    return np.random.default_rng(shuffle_seed + epoch - 1).permutation(sample_count)


def iterate_minibatches(
    X,
    y,
    sample_ids,
    *,
    batch_size: int,
    shuffle_seed: int,
    epoch: int,
    permutation: np.ndarray | None = None,
):
    """Yield every aligned training row exactly once, allowing one final short batch."""
    features = np.asarray(X)
    labels = np.asarray(y)
    identifiers = np.asarray(sample_ids)
    if features.ndim != 2 or labels.ndim != 1 or identifiers.ndim != 1:
        raise TrainingDataError("mini-batch inputs must be matrix/vector/vector")
    if not (features.shape[0] == labels.shape[0] == identifiers.shape[0]) or features.shape[0] < 1:
        raise TrainingDataError("mini-batch inputs must have the same non-zero row count")
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size < 1:
        raise TrainingDataError("batch_size must be a positive integer")
    order = (
        epoch_permutation(features.shape[0], shuffle_seed=shuffle_seed, epoch=epoch)
        if permutation is None
        else np.asarray(permutation)
    )
    if order.shape != (features.shape[0],) or not np.issubdtype(order.dtype, np.integer):
        raise TrainingDataError("permutation must contain one integer index per row")
    if not np.array_equal(np.sort(order), np.arange(features.shape[0])):
        raise TrainingDataError("permutation must contain every row exactly once")
    for start in range(0, features.shape[0], batch_size):
        indices = np.array(order[start : start + batch_size], dtype=np.int64, copy=True)
        yield MiniBatch(
            X=np.array(features[indices], copy=True),
            y=np.array(labels[indices], copy=True),
            sample_ids=np.array(identifiers[indices], copy=True),
            indices=indices,
        )
