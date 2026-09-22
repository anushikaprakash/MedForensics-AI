"""Strict shared validation for the local Phase 13 inference boundary."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import numpy as np

from self_ai.src.explainability.validators import canonical_json_hash


class InferenceError(ValueError):
    """Base class for a controlled inference refusal."""


class InferenceConfigurationError(InferenceError):
    """The frozen runtime configuration is missing or incompatible."""


class InferenceInputError(InferenceError):
    """A normalized event does not satisfy the supported input contract."""


class InferenceContextError(InferenceError):
    """Prior-event context is malformed, cross-scope, duplicate, or future-dated."""


class InferenceNumericalError(InferenceError):
    """A runtime tensor failed shape, finiteness, or probability validation."""


def read_inference_config(path: str | Path) -> dict:
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InferenceConfigurationError("inference configuration is missing or malformed") from exc
    if not isinstance(value, dict):
        raise InferenceConfigurationError("inference configuration must be a JSON object")
    required = {
        "inference_config_version",
        "result_schema_version",
        "input_contract_version",
        "generate_explanation",
        "top_k",
        "strict_integrity",
        "softmax_validation_tolerance",
        "allow_batch",
        "include_full_technical_attribution",
        "local_only",
        "training_allowed",
        "preprocessing_refit_allowed",
        "locked_test_inference_allowed",
    }
    if not required.issubset(value):
        raise InferenceConfigurationError("inference configuration is incomplete")
    if value["strict_integrity"] is not True or value["local_only"] is not True:
        raise InferenceConfigurationError("Phase 13 requires strict local integrity")
    if (
        value["training_allowed"] is not False
        or value["preprocessing_refit_allowed"] is not False
        or value["locked_test_inference_allowed"] is not False
    ):
        raise InferenceConfigurationError("inference configuration violates frozen-model boundaries")
    if value["allow_batch"] is not False:
        raise InferenceConfigurationError("Phase 13 configuration must keep optional batch inference disabled")
    if not isinstance(value["generate_explanation"], bool) or not isinstance(
        value["include_full_technical_attribution"], bool
    ):
        raise InferenceConfigurationError("inference boolean settings are invalid")
    top_k = value["top_k"]
    tolerance = value["softmax_validation_tolerance"]
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
        raise InferenceConfigurationError("top_k must be a positive integer")
    if (
        isinstance(tolerance, bool)
        or not isinstance(tolerance, (int, float))
        or not np.isfinite(tolerance)
        or tolerance < 0
    ):
        raise InferenceConfigurationError("softmax tolerance must be finite and non-negative")
    for name in ("inference_config_version", "result_schema_version", "input_contract_version"):
        if not isinstance(value[name], str) or not value[name]:
            raise InferenceConfigurationError(f"{name} must be a non-empty version string")
    return value


def parse_utc_timestamp(value, *, field: str) -> tuple[datetime, str]:
    if not isinstance(value, str) or not value.strip():
        raise InferenceInputError(f"{field} must be a non-empty ISO-8601 UTC string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InferenceInputError(f"{field} is not a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise InferenceInputError(f"{field} must be normalized to UTC with Z or +00:00")
    normalized = parsed.astimezone(timezone.utc)
    timespec = "microseconds" if normalized.microsecond else "seconds"
    canonical = normalized.isoformat(timespec=timespec).replace("+00:00", "Z")
    return normalized, canonical


def require_finite_vector(values, *, width: int, name: str) -> np.ndarray:
    try:
        array = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise InferenceNumericalError(f"{name} must be a real numeric vector") from exc
    if array.shape != (width,):
        raise InferenceNumericalError(f"{name} must have shape ({width},)")
    if not np.isfinite(array).all():
        raise InferenceNumericalError(f"{name} contains NaN or infinity")
    return np.array(array, dtype=np.float64, copy=True)


def immutable_json_hash(value) -> str:
    """Hash JSON-compatible state and reject NaN/Infinity through canonical serialization."""
    try:
        return canonical_json_hash(value)
    except (TypeError, ValueError) as exc:
        raise InferenceNumericalError("runtime state is not finite canonical JSON") from exc
