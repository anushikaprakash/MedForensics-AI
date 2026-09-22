"""Verified local inference and transparent sensitivity explanations for v3."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from self_ai.v3.calibration import softmax
from self_ai.v3.feature_contract import FEATURE_ORDER, build_feature_records
from self_ai.v3.preprocessing import transform
from self_ai.v3.training import forward, load_weights


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MFAICoreV3:
    def __init__(self, release_dir: str | Path):
        self.root = Path(release_dir).resolve(); manifest = _json(self.root / "MODEL_BUNDLE_MANIFEST.json")
        for name, expected in manifest["files"].items():
            path = self.root / name
            if not path.is_file() or _sha(path) != expected:
                raise ValueError(f"MFAI-Core v3 bundle verification failed: {name}")
        self.labels = tuple(item["name"] for item in _json(self.root / "label_map_v3.json")["labels"])
        self.feature_contract = _json(self.root / "feature_contract_v3.json")
        if self.feature_contract["ordered_features"] != list(FEATURE_ORDER): raise ValueError("feature-order mismatch")
        self.preprocessing = _json(self.root / "preprocessing_v3.json")
        self.calibration = _json(self.root / "calibration_v3.json")
        self.confidence_policy = _json(self.root / "confidence_policy_v3.json")
        self.params = load_weights(self.root)
        self.model_hash = manifest["model_identity_sha256"]

    def predict_matrix(self, matrix: np.ndarray) -> list[dict[str, Any]]:
        if matrix.ndim != 2 or matrix.shape[1] != len(FEATURE_ORDER) or not np.isfinite(matrix).all():
            raise ValueError("MFAI-Core v3 requires a finite 41-column matrix")
        _, logits, _, _ = forward(matrix, self.params); probabilities = softmax(logits, self.calibration["temperature"])
        results = []
        for row_index, scores in enumerate(probabilities):
            selected = int(scores.argmax()); confidence = float(scores[selected]); impacts = []
            for column, name in enumerate(FEATURE_ORDER):
                occluded = matrix[row_index:row_index + 1].copy(); occluded[0, column] = 0.0
                _, changed_logits, _, _ = forward(occluded, self.params); changed = softmax(changed_logits, self.calibration["temperature"])[0, selected]
                impacts.append((name, float(confidence - changed), float(matrix[row_index, column])))
            supporting = sorted((x for x in impacts if x[1] > 0), key=lambda x: x[1], reverse=True)[:5]
            opposing = sorted((x for x in impacts if x[1] < 0), key=lambda x: x[1])[:3]
            results.append({
                "model": "MFAI-Core", "version": "3.0.0", "model_hash": self.model_hash,
                "predicted_class_id": selected, "predicted_class": self.labels[selected],
                "class_scores": {name: float(scores[i]) for i, name in enumerate(self.labels)},
                "calibrated_confidence": confidence,
                "confidence_flag": "HIGH_CONFIDENCE" if confidence >= self.confidence_policy["threshold"] else "LOW_CONFIDENCE_REVIEW_REQUIRED",
                "confidence_threshold": self.confidence_policy["threshold"],
                "explanation": {
                    "method": "local feature-zeroing sensitivity; association, not causation",
                    "supporting": [{"feature": n, "score_delta": d, "observed_value": v} for n, d, v in supporting],
                    "opposing": [{"feature": n, "score_delta": d, "observed_value": v} for n, d, v in opposing],
                },
            })
        return results

    def predict_feature_records(self, records: list[dict]) -> list[dict[str, Any]]:
        return self.predict_matrix(transform(records, self.preprocessing))

    def predict_observations(self, rows: list[dict], case_keys: list[str]) -> list[dict[str, Any]]:
        return self.predict_feature_records(build_feature_records(rows, case_keys))

