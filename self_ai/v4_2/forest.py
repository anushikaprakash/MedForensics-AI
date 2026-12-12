"""Small deterministic Extra-Trees binary probability model.

The forest is deliberately local and dependency-free.  It is used for the
hierarchical NORMAL/SUSPICIOUS gate and for correlation, not as an eighth
incident class.  Bootstrap groups make each behavioral/domain stratum carry
equal training mass.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class ForestSpec:
    trees: int = 61
    maximum_depth: int = 8
    minimum_leaf: int = 3
    maximum_features: int = 18
    thresholds: tuple[float, ...] = (0.12, 0.25, 0.40, 0.55, 0.70, 0.85)
    seed: int = 4_202_101


class BinaryExtraForest:
    """Serializable binary forest returning a smoothed positive probability."""

    def __init__(self, spec: ForestSpec, trees: list[list[dict]] | None = None):
        self.spec = spec
        self.trees = trees or []

    @staticmethod
    def _impurity(labels: np.ndarray) -> float:
        if labels.size == 0:
            return 0.0
        positive = float(labels.mean())
        return labels.size * 2.0 * positive * (1.0 - positive)

    def _grow(
        self,
        values: np.ndarray,
        labels: np.ndarray,
        indices: np.ndarray,
        depth: int,
        rng: np.random.Generator,
        nodes: list[dict],
    ) -> int:
        current = len(nodes)
        target = labels[indices]
        probability = float((target.sum() + 1.0) / (target.size + 2.0))
        nodes.append({"p": probability, "f": -1, "t": 0.0, "l": -1, "r": -1})
        if depth <= 0 or indices.size < 2 * self.spec.minimum_leaf or target.min() == target.max():
            return current
        feature_count = values.shape[1]
        candidate_features = rng.choice(
            feature_count,
            size=min(self.spec.maximum_features, feature_count),
            replace=False,
        )
        best: tuple[float, int, float, np.ndarray] | None = None
        for feature in candidate_features:
            column = values[indices, feature]
            for threshold in np.unique(np.quantile(column, self.spec.thresholds)):
                left = column <= threshold
                left_count = int(left.sum())
                if left_count < self.spec.minimum_leaf or indices.size - left_count < self.spec.minimum_leaf:
                    continue
                score = self._impurity(labels[indices[left]]) + self._impurity(labels[indices[~left]])
                if best is None or score < best[0]:
                    best = (score, int(feature), float(threshold), left)
        if best is None:
            return current
        _, feature, threshold, left = best
        left_node = self._grow(values, labels, indices[left], depth - 1, rng, nodes)
        right_node = self._grow(values, labels, indices[~left], depth - 1, rng, nodes)
        nodes[current].update({"f": feature, "t": threshold, "l": left_node, "r": right_node})
        return current

    def fit(
        self,
        values: np.ndarray,
        labels: np.ndarray,
        bootstrap_groups: Iterable[np.ndarray],
        *,
        samples_per_group: int = 90,
    ) -> "BinaryExtraForest":
        matrix = np.asarray(values, dtype=np.float64)
        truth = np.asarray(labels, dtype=np.int64)
        groups = [np.asarray(group, dtype=np.int64) for group in bootstrap_groups]
        if matrix.ndim != 2 or truth.shape != (matrix.shape[0],):
            raise ValueError("binary forest requires [rows, features] and one label per row")
        if not groups or any(group.size == 0 for group in groups):
            raise ValueError("every binary forest bootstrap group must contain rows")
        rng = np.random.default_rng(self.spec.seed)
        self.trees = []
        for _ in range(self.spec.trees):
            bootstrap = np.concatenate(
                [rng.choice(group, size=samples_per_group, replace=True) for group in groups]
            )
            nodes: list[dict] = []
            self._grow(matrix, truth, bootstrap, self.spec.maximum_depth, rng, nodes)
            self.trees.append(nodes)
        return self

    def predict_proba(self, values: np.ndarray) -> np.ndarray:
        matrix = np.asarray(values, dtype=np.float64)
        if matrix.ndim != 2 or not self.trees:
            raise ValueError("fitted binary forest requires a two-dimensional matrix")
        result = np.zeros(matrix.shape[0], dtype=np.float64)
        for nodes in self.trees:
            for row_index, row in enumerate(matrix):
                node_index = 0
                while nodes[node_index]["f"] >= 0:
                    node = nodes[node_index]
                    node_index = node["l"] if row[node["f"]] <= node["t"] else node["r"]
                result[row_index] += nodes[node_index]["p"]
        return result / len(self.trees)

    @property
    def parameter_count(self) -> int:
        # Split thresholds and smoothed leaf probabilities are fitted numeric
        # values. Feature indices and child offsets are structural metadata.
        return int(sum(2 if node["f"] >= 0 else 1 for tree in self.trees for node in tree))

    def to_dict(self) -> dict:
        return {"spec": self.spec.__dict__, "trees": self.trees, "parameter_count": self.parameter_count}

    @classmethod
    def from_dict(cls, value: dict) -> "BinaryExtraForest":
        spec_value = dict(value["spec"])
        spec_value["thresholds"] = tuple(spec_value["thresholds"])
        return cls(ForestSpec(**spec_value), list(value["trees"]))
