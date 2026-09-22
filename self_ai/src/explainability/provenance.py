"""Prediction provenance and non-circular canonical record hashing."""

from __future__ import annotations

from datetime import datetime
import uuid

from .validators import canonical_json_hash, sha256_file


PREDICTION_NAMESPACE = uuid.UUID("1725664e-adfa-5c87-9064-dccb93c16ec2")


def deterministic_prediction_id(
    *, model_weight_hash: str, dataset_split: str, sample_identifier: str, explanation_version: str
) -> str:
    """Create a local UUID that does not encode a class or incident type."""
    if dataset_split not in {"train", "validation", "test"}:
        raise ValueError("prediction IDs require a canonical research partition")
    material = f"{model_weight_hash}:{dataset_split}:{sample_identifier}:{explanation_version}"
    return str(uuid.uuid5(PREDICTION_NAMESPACE, material))


def build_prediction_provenance(bundle, *, prediction_id: str, prediction_timestamp: str) -> dict:
    try:
        datetime.fromisoformat(prediction_timestamp.replace("Z", "+00:00"))
        uuid.UUID(prediction_id)
    except (TypeError, ValueError) as exc:
        raise ValueError("prediction timestamp or ID is invalid") from exc
    manifest = bundle.bundle_manifest
    return {
        "prediction_id": prediction_id,
        "prediction_timestamp": prediction_timestamp,
        "model_name": manifest["model_name"],
        "model_version": manifest["model_version"],
        "model_weight_hash": manifest["weight_hash"],
        "architecture_version": manifest["architecture_version"],
        "training_manifest_hash": sha256_file(bundle.root / "training_manifest.json"),
        "dataset_version": manifest["dataset_version"],
        "dataset_manifest_hash": sha256_file(bundle.root / "dataset_manifest.json"),
        "feature_schema_version": manifest["feature_schema_version"],
        "feature_schema_hash": sha256_file(bundle.root / "feature_schema.json"),
        "feature_order_version": manifest["feature_order_version"],
        "feature_order_hash": sha256_file(bundle.root / "feature_order.json"),
        "preprocessing_version": manifest["preprocessing_version"],
        "preprocessing_state_hash": sha256_file(bundle.root / "preprocessing_state.json"),
        "label_map_version": manifest["label_map_version"],
        "label_map_hash": sha256_file(bundle.root / "label_map.json"),
        "explanation_method_version": manifest["explanation_version"],
        "locally_trained_model": True,
        "external_AI_used": False,
    }


def attach_prediction_record_hash(record: dict) -> dict:
    if "prediction_record_hash" in record:
        raise ValueError("record hash must be absent before canonical hashing")
    result = dict(record)
    result["prediction_record_hash"] = canonical_json_hash(record)
    return result


def verify_prediction_record_hash(record: dict) -> bool:
    expected = record.get("prediction_record_hash")
    if not isinstance(expected, str):
        return False
    payload = {key: value for key, value in record.items() if key != "prediction_record_hash"}
    return canonical_json_hash(payload) == expected
