"""Processed numerical matrix validation."""

import numpy as np


def validate_matrix(X,y,sample_ids,expected_rows,feature_count,label_ids):
    errors={"nan_count":int(np.isnan(X).sum()),"infinity_count":int(np.isinf(X).sum()),"invalid_labels":int(sum(int(v) not in label_ids for v in y)),"duplicate_sample_ids":len(sample_ids)-len(set(sample_ids.tolist()))}
    if X.shape!=(expected_rows,feature_count): raise ValueError(f"unexpected X shape {X.shape}")
    if y.shape!=(expected_rows,) or sample_ids.shape!=(expected_rows,): raise ValueError("row-aligned arrays do not match")
    if any(errors.values()): raise ValueError(f"matrix validation failed: {errors}")
    return errors
