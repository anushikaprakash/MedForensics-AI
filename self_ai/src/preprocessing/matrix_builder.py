"""Build fixed-order feature/label matrices without including provenance."""

import numpy as np

from .feature_extractor import ordered_unscaled_vector


def build_unscaled(records,feature_order,label_map):
    X=np.vstack([ordered_unscaled_vector(row,feature_order) for row in records])
    y=np.asarray([label_map[row["target"]["label_name"]] for row in records],dtype=np.int64)
    sample_ids=np.asarray([row["sample_id"] for row in records],dtype="U32")
    scenario_ids=np.asarray([row["provenance"]["scenario_instance_id"] for row in records],dtype="U32")
    if len(set(sample_ids.tolist()))!=len(sample_ids): raise ValueError("duplicate sample ID")
    return X,y,sample_ids,scenario_ids
