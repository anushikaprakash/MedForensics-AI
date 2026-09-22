"""MFAI-Core v2 Phase 2: deterministic TRAIN/VALIDATION-only NumPy experiments."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import numpy as np

from self_ai.src.baselines.metrics import classification_metrics

V2 = Path(__file__).resolve().parent
LABELS = ("NORMAL", "AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY", "SUSPICIOUS_EHR_ACCESS", "FILE_RANSOMWARE_ACTIVITY", "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", "SYSTEM_AVAILABILITY_INCIDENT")
MINORITY_IDS = (1, 2, 3, 4, 5, 6)
ALLOWED_SPLITS = {"train": V2 / "data/train/train_v2.jsonl", "validation": V2 / "data/validation/validation_v2.jsonl"}


@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    hidden: tuple[int, ...]
    weighted: bool
    seed: int
    learning_rate: float = 0.035
    batch_size: int = 128
    max_epochs: int = 300
    patience: int = 35
    minimum_delta: float = 1e-5


CANDIDATES = (
    Candidate("A1_UNWEIGHTED", (24, 12), False, 260901),
    Candidate("A1_WEIGHTED", (24, 12), True, 260901),
    Candidate("A2_WEIGHTED", (32, 16), True, 260902),
    Candidate("A3_WEIGHTED", (48, 24), True, 260903),
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_split(name: str, *, v2_root: Path = V2) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Load only an allowlisted development split; locked/robustness names fail closed."""
    if name not in ALLOWED_SPLITS:
        raise PermissionError(f"Phase 2 may load only TRAIN/VALIDATION, not {name!r}")
    path = v2_root / ALLOWED_SPLITS[name].relative_to(V2)
    if "locked_test" in str(path).lower():
        raise PermissionError("locked-test access is forbidden in Phase 2")
    schema = _json(v2_root / "config/feature_schema_v2.json")
    state = _json(v2_root / "artifacts/preprocessing_state_v2.json")
    label_map = _json(v2_root / "config/label_map_v2.json")
    order = schema["ordered_features"]
    if schema.get("version") != "2.0.0" or len(order) != 40 or schema.get("feature_count") != 40:
        raise ValueError("v2 feature contract must contain exactly 40 ordered features")
    if state.get("version") != "2.0.0" or state.get("fitted_on") != "train only":
        raise ValueError("v2 train-fitted preprocessing contract mismatch")
    names = [x["name"] for x in label_map.get("labels", [])]
    if label_map.get("version") != "2.0.0" or names != list(LABELS):
        raise ValueError("v2 seven-label contract mismatch")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    X = np.asarray([[row["features"][feature] for feature in order] for row in rows], dtype=np.float64)
    y = np.asarray([row["target"]["label_id"] for row in rows], dtype=np.int64)
    for index, feature in enumerate(order):
        if feature in state["count_features"]:
            bounds = state["count_features"][feature]
            X[:, index] = np.log1p(X[:, index])
            width = bounds["maximum"] - bounds["minimum"]
            X[:, index] = (X[:, index] - bounds["minimum"]) / width if width else 0.0
    if X.shape != (len(rows), 40) or y.shape != (len(rows),) or not np.isfinite(X).all():
        raise ValueError("invalid v2 matrix dimensions or non-finite values")
    if any(set(row) != {"sample_id", "observable", "features", "provenance", "target"} for row in rows):
        raise ValueError("unexpected dataset fields; truth/provenance must remain outside matrix")
    return X, y, order


def class_weights_from_train(y: np.ndarray) -> np.ndarray:
    counts = np.bincount(y, minlength=7).astype(np.float64)
    if np.any(counts == 0):
        raise ValueError("every v2 class requires TRAIN support")
    return y.size / (7.0 * counts)


def weighted_cross_entropy(probabilities: np.ndarray, y: np.ndarray, weights: np.ndarray) -> float:
    sample_weights = weights[y]
    return float(np.sum(-np.log(np.clip(probabilities[np.arange(y.size), y], 1e-12, 1.0)) * sample_weights) / np.sum(sample_weights))


def _initialise(widths: tuple[int, ...], seed: int) -> list[tuple[np.ndarray, np.ndarray]]:
    rng = np.random.default_rng(seed)
    return [(rng.normal(0.0, np.sqrt(2.0 / a), (a, b)).astype(np.float64), np.zeros(b, dtype=np.float64)) for a, b in zip(widths[:-1], widths[1:])]


def _forward(X: np.ndarray, params: list[tuple[np.ndarray, np.ndarray]]) -> tuple[np.ndarray, list[np.ndarray], list[np.ndarray]]:
    activations = [X]; pre = []
    for W, b in params[:-1]:
        z = activations[-1] @ W + b; pre.append(z); activations.append(np.maximum(z, 0.0))
    logits = activations[-1] @ params[-1][0] + params[-1][1]; pre.append(logits)
    shifted = logits - logits.max(axis=1, keepdims=True); exp = np.exp(shifted); probabilities = exp / exp.sum(axis=1, keepdims=True)
    return probabilities, activations, pre


def _loss(probabilities: np.ndarray, y: np.ndarray, weights: np.ndarray | None) -> float:
    if weights is None:
        return float(np.mean(-np.log(np.clip(probabilities[np.arange(y.size), y], 1e-12, 1.0))))
    return weighted_cross_entropy(probabilities, y, weights)


def _step(X: np.ndarray, y: np.ndarray, params: list[tuple[np.ndarray, np.ndarray]], lr: float, weights: np.ndarray | None) -> None:
    p, acts, pre = _forward(X, params)
    grad = p.copy(); grad[np.arange(y.size), y] -= 1.0
    if weights is None: grad /= y.size
    else:
        sw = weights[y]; grad *= sw[:, None] / sw.sum()
    for i in range(len(params) - 1, -1, -1):
        W, b = params[i]; dW = acts[i].T @ grad; db = grad.sum(axis=0)
        if i: grad = (grad @ W.T) * (pre[i - 1] > 0.0)
        params[i] = (W - lr * dW, b - lr * db)


def parameter_count(hidden: tuple[int, ...]) -> int:
    widths = (40,) + hidden + (7,)
    return sum(a * b + b for a, b in zip(widths[:-1], widths[1:]))


def normal_control(metrics: dict[str, Any]) -> dict[str, Any]:
    matrix = np.asarray(metrics["confusion_matrix"])
    support = int(matrix[0].sum()); correct = int(matrix[0, 0]); false = support - correct
    return {"normal_support": support, "normal_predicted_correctly": correct, "anomaly_false_positives": false, "normal_false_positive_rate": false / support if support else 0.0}


def train_candidate(candidate: Candidate, X_train: np.ndarray, y_train: np.ndarray, X_val: np.ndarray, y_val: np.ndarray) -> dict[str, Any]:
    widths = (40,) + candidate.hidden + (7,); params = _initialise(widths, candidate.seed)
    weights = class_weights_from_train(y_train) if candidate.weighted else None
    rng = np.random.default_rng(candidate.seed + 1000); best_loss = float("inf"); best_epoch = 0; best = None; stale = 0; history = []
    for epoch in range(1, candidate.max_epochs + 1):
        order = rng.permutation(y_train.size)
        for start in range(0, y_train.size, candidate.batch_size):
            take = order[start:start + candidate.batch_size]
            _step(X_train[take], y_train[take], params, candidate.learning_rate, weights)
        train_p, _, _ = _forward(X_train, params); val_p, _, _ = _forward(X_val, params)
        val_pred = val_p.argmax(axis=1); metrics = classification_metrics(y_val, val_pred, LABELS)
        train_loss = _loss(train_p, y_train, weights); val_loss = _loss(val_p, y_val, weights)
        history.append({"epoch": epoch, "training_loss": train_loss, "validation_loss": val_loss, "validation_accuracy": metrics["accuracy"], "validation_macro_f1": metrics["macro_f1"], "early_stop_stale_epochs": stale})
        if not np.isfinite(train_loss + val_loss) or any(not np.isfinite(x).all() for pair in params for x in pair): raise FloatingPointError("non-finite Phase 2 training state")
        if val_loss < best_loss - candidate.minimum_delta:
            best_loss, best_epoch, stale = val_loss, epoch, 0; best = [(W.copy(), b.copy()) for W, b in params]
        else: stale += 1
        if stale >= candidate.patience: break
    if best is None: raise RuntimeError("no valid checkpoint")
    probabilities, _, _ = _forward(X_val, best); predictions = probabilities.argmax(axis=1); metrics = classification_metrics(y_val, predictions, LABELS)
    metrics["validation_loss"] = _loss(probabilities, y_val, weights); metrics["normal_control"] = normal_control(metrics)
    metrics["minority_mean_recall"] = float(np.mean([metrics["per_class"][i]["recall"] for i in MINORITY_IDS]))
    return {"candidate": candidate, "parameters": best, "history": history, "metrics": metrics, "epochs_completed": len(history), "best_epoch": best_epoch, "class_weights": None if weights is None else weights.tolist()}


def selection_key(result: dict[str, Any]) -> tuple[float, float, float, float, int]:
    m = result["metrics"]
    return (m["macro_f1"], m["minority_mean_recall"], m["weighted_f1"], -m["validation_loss"], -parameter_count(result["candidate"].hidden))


def select_candidate(results: list[dict[str, Any]]) -> dict[str, Any]:
    viable = [r for r in results if all(r["metrics"]["per_class"][i]["recall"] > 0 for i in MINORITY_IDS)]
    return max(viable or results, key=selection_key)


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _save_result(root: Path, result: dict[str, Any], contracts: dict[str, str]) -> dict[str, str]:
    c: Candidate = result["candidate"]; target = root / "candidates" / c.candidate_id; target.mkdir(parents=True, exist_ok=True)
    arrays = {f"W{i}": W.tolist() for i, (W, _) in enumerate(result["parameters"])} | {f"b{i}": b.tolist() for i, (_, b) in enumerate(result["parameters"])}
    _write_json(target / "weights.json", arrays)
    architecture = {"candidate_id": c.candidate_id, "architecture": [40, *c.hidden, 7], "parameter_count": parameter_count(c.hidden), "activation": "ReLU hidden / softmax output", "initialization": "deterministic He normal", "dtype": "float64"}
    config = {"seed": c.seed, "optimizer": "from-scratch mini-batch gradient descent", "learning_rate": c.learning_rate, "batch_size": c.batch_size, "max_epochs": c.max_epochs, "patience": c.patience, "minimum_delta": c.minimum_delta, "class_weight_strategy": "balanced TRAIN-only" if c.weighted else "unweighted", "early_stopping": "validation weighted loss" if c.weighted else "validation unweighted loss", "locked_test_evaluated": False}
    _write_json(target / "architecture.json", architecture); _write_json(target / "training_config.json", config); _write_json(target / "training_history.json", result["history"]); _write_json(target / "validation_metrics.json", result["metrics"]); _write_json(target / "class_weights.json", {"weights": result["class_weights"], "derived_from": "TRAIN only"})
    _write_json(target / "contracts.json", contracts)
    files = sorted(p.name for p in target.iterdir() if p.name != "artifact_hashes.json")
    hashes = {name: sha256(target / name) for name in files}; _write_json(target / "artifact_hashes.json", {"algorithm": "SHA-256", "files": hashes})
    return hashes


def load_candidate(candidate_dir: Path) -> list[tuple[np.ndarray, np.ndarray]]:
    architecture = _json(candidate_dir / "architecture.json")["architecture"]; data = _json(candidate_dir / "weights.json")
    params = [(np.asarray(data[f"W{i}"], dtype=np.float64), np.asarray(data[f"b{i}"], dtype=np.float64)) for i in range(len(architecture) - 1)]
    if any(W.shape != (architecture[i], architecture[i + 1]) or b.shape != (architecture[i + 1],) for i, (W, b) in enumerate(params)): raise ValueError("serialized candidate shape mismatch")
    return params


def run(output_root: Path | None = None) -> dict[str, Any]:
    root = output_root or V2 / "models/phase2"; X_train, y_train, order = load_split("train"); X_val, y_val, _ = load_split("validation")
    access = _json(V2 / "config/locked_test_access.json")
    if access.get("access_count") != 0 or access.get("access_allowed") is not False: raise PermissionError("locked-test access state is not pristine")
    v1_freeze = V2.parent / "release/final_freeze_manifest.json"; v1_hash_before = sha256(v1_freeze)
    if root.exists(): shutil.rmtree(root)
    contracts = {name: sha256(path) for name, path in {"feature_schema": V2/"config/feature_schema_v2.json", "label_map": V2/"config/label_map_v2.json", "preprocessing": V2/"artifacts/preprocessing_state_v2.json", "train": ALLOWED_SPLITS["train"], "validation": ALLOWED_SPLITS["validation"]}.items()}
    results = [train_candidate(c, X_train, y_train, X_val, y_val) for c in CANDIDATES]
    for result in results: _save_result(root, result, contracts)
    selected = select_candidate(results); selected_id = selected["candidate"].candidate_id
    repeat = train_candidate(selected["candidate"], X_train, y_train, X_val, y_val)
    reproducible = all(np.array_equal(a, b) for pair1, pair2 in zip(selected["parameters"], repeat["parameters"]) for a, b in zip(pair1, pair2)) and selected["history"] == repeat["history"] and selected["metrics"] == repeat["metrics"]
    frozen = {"status": "FROZEN FOR PHASE 3; LOCKED TEST NOT EVALUATED", "selected_candidate": selected_id, "selection_protocol": ["validation macro F1", "minority mean recall", "weighted F1", "lower validation loss", "lower parameter count"], "architecture": [40, *selected["candidate"].hidden, 7], "parameter_count": parameter_count(selected["candidate"].hidden), "training_config": _json(root/"candidates"/selected_id/"training_config.json"), "contracts": contracts, "feature_order": order, "reproducibility": {"same_seed_exact": reproducible}, "locked_test_evaluated": False, "locked_test_access_count": 0}
    _write_json(root / "selected_configuration.json", frozen)
    comparison = [{"candidate_id": r["candidate"].candidate_id, "architecture": [40,*r["candidate"].hidden,7], "parameter_count": parameter_count(r["candidate"].hidden), "weighted": r["candidate"].weighted, "epochs": r["epochs_completed"], "best_epoch": r["best_epoch"], "metrics": r["metrics"]} for r in results]
    _write_json(root / "candidate_comparison.json", comparison)
    if sha256(v1_freeze) != v1_hash_before: raise RuntimeError("v1 freeze manifest changed")
    summary = {"training_count": int(y_train.size), "validation_count": int(y_val.size), "selected_candidate": selected_id, "reproducible": reproducible, "locked_test_access_count": 0, "v1_freeze_manifest_sha256": v1_hash_before, "comparison": comparison}
    _write_json(root / "phase2_manifest.json", summary); return summary


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
