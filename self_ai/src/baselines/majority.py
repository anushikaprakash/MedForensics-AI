"""Training-only majority-class reference predictor."""

import numpy as np


class MajorityClassPredictor:
    """Always predict the most frequent training label; ties use lowest ID."""

    def __init__(self, class_names):
        self.class_names = list(class_names)
        self.majority_class_id = None
        self.training_class_counts = None
        self.fitted_on = None

    def fit(self, y, partition="train"):
        if partition != "train":
            raise ValueError("majority class may be fitted on the training partition only")
        labels = np.asarray(y, dtype=np.int64)
        if labels.ndim != 1 or not labels.size:
            raise ValueError("training labels must be a non-empty vector")
        if labels.min() < 0 or labels.max() >= len(self.class_names):
            raise ValueError("training labels are outside the canonical label map")
        counts = np.bincount(labels, minlength=len(self.class_names))
        self.majority_class_id = int(np.flatnonzero(counts == counts.max())[0])
        self.training_class_counts = {
            self.class_names[index]: int(count) for index, count in enumerate(counts)
        }
        self.fitted_on = "training partition only"
        return self

    def predict(self, X):
        if self.majority_class_id is None:
            raise RuntimeError("majority predictor is not fitted")
        array = np.asarray(X)
        if array.ndim != 2:
            raise ValueError("X must be a two-dimensional matrix")
        return np.full(array.shape[0], self.majority_class_id, dtype=np.int64)

    def state(self):
        if self.majority_class_id is None:
            raise RuntimeError("majority predictor is not fitted")
        return {
            "baseline": "majority_class",
            "version": "1.0.0",
            "fitted_on": self.fitted_on,
            "tie_policy": "lowest canonical class ID",
            "majority_class_id": self.majority_class_id,
            "majority_class_name": self.class_names[self.majority_class_id],
            "training_class_counts": self.training_class_counts,
        }

