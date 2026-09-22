"""Phase 5 matrix, probability, and selection-boundary validators."""

import numpy as np


def validate_training_matrix(X, y, expected_rows, expected_features, output_classes):
    features = np.asarray(X)
    labels = np.asarray(y)
    if features.shape != (expected_rows, expected_features):
        raise ValueError(f"unexpected feature matrix shape: {features.shape}")
    if labels.shape != (expected_rows,):
        raise ValueError(f"unexpected label shape: {labels.shape}")
    if not np.isfinite(features).all():
        raise ValueError("feature matrix contains NaN or infinity")
    if labels.min() < 0 or labels.max() >= output_classes:
        raise ValueError("label vector contains invalid class IDs")


def validate_probabilities(probabilities):
    values = np.asarray(probabilities, dtype=np.float64)
    if values.ndim != 2 or not np.isfinite(values).all():
        raise ValueError("probabilities must be a finite matrix")
    if (values < 0).any() or (values > 1).any():
        raise ValueError("probabilities must remain in [0, 1]")
    if not np.allclose(values.sum(axis=1), 1.0, atol=1e-12):
        raise ValueError("probability rows must sum to one")
    return True


def require_validation_selection(evaluation_partition, test_artifact=None):
    if evaluation_partition != "validation":
        raise ValueError("model selection must use validation results only")
    if test_artifact is not None:
        raise ValueError("locked test artifacts must not enter model selection")

