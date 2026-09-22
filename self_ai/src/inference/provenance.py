"""Phase 13 runtime provenance and deterministic input/prediction identifiers."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

from self_ai.src.explainability.validators import canonical_json_hash, sha256_file


INFERENCE_PREDICTION_NAMESPACE = uuid.UUID("1f464a1d-1015-5b77-bfc9-0f3f12e87ca2")


def prediction_timestamp(value: str | None = None) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError) as exc:
        raise ValueError("prediction timestamp must be valid ISO-8601") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("prediction timestamp must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def deterministic_prediction_id(
    *, model_weight_hash: str, input_event_hash: str, context_hash: str, result_schema_version: str
) -> str:
    material = f"{model_weight_hash}:{input_event_hash}:{context_hash}:{result_schema_version}"
    return str(uuid.uuid5(INFERENCE_PREDICTION_NAMESPACE, material))


def build_static_inference_provenance(
    bundle,
    config: dict,
    *,
    config_path,
) -> dict:
    """Resolve verified artifact identities once during engine initialization."""
    manifest = bundle.bundle_manifest
    return {
        "model_name": manifest["model_name"],
        "model_version": manifest["model_version"],
        "model_weight_hash": manifest["weight_hash"],
        "bundle_name": manifest["bundle_name"],
        "bundle_version": manifest["bundle_version"],
        "bundle_manifest_hash": sha256_file(bundle.root / "bundle_manifest.json"),
        "architecture_version": manifest["architecture_version"],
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
        "training_manifest_hash": sha256_file(bundle.root / "training_manifest.json"),
        "selection_manifest_hash": sha256_file(bundle.root / "selection_manifest.json"),
        "explanation_version": manifest["explanation_version"],
        "inference_config_version": config["inference_config_version"],
        "inference_config_hash": sha256_file(config_path),
        "locally_trained_model": True,
        "local_inference": True,
        "external_AI_used": False,
    }


def build_inference_provenance(
    static_provenance: dict,
    *,
    prediction_id: str,
    timestamp: str,
    source_event_id: str | None,
    context_event_ids: list[str],
) -> dict:
    """Attach per-call traceability without rereading verified bundle files."""
    return {
        "prediction_id": prediction_id,
        "prediction_timestamp": timestamp,
        "source_event_id": source_event_id,
        "context_source_event_ids": list(context_event_ids),
        **static_provenance,
    }


def computation_contract_hash(*, prediction: dict, explanation: dict) -> str:
    return canonical_json_hash({"prediction": prediction, "explanation": explanation})
