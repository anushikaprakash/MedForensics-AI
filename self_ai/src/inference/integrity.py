"""In-memory immutability checks for a bundle verified once at engine creation."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib

import numpy as np

from self_ai.src.explainability.validators import sha256_file


def parameter_state_hash(network) -> str:
    digest = hashlib.sha256()
    for parameter in network.parameters:
        for label, array in (("weights", parameter.weights), ("biases", parameter.biases)):
            values = np.asarray(array, dtype=np.float64)
            digest.update(parameter.layer_name.encode("utf-8"))
            digest.update(label.encode("utf-8"))
            digest.update(str(values.shape).encode("ascii"))
            digest.update(values.tobytes(order="C"))
    return digest.hexdigest()


def freeze_model_parameters(network) -> None:
    for parameter in network.parameters:
        parameter.weights.setflags(write=False)
        parameter.biases.setflags(write=False)


@dataclass(frozen=True, slots=True)
class RuntimeIntegrityState:
    model_weight_file_hash: str
    parameter_state_hash: str
    preprocessing_state_file_hash: str
    preprocessing_runtime_state_hash: str
    bundle_manifest_hash: str
    artifact_hash_manifest_hash: str

    @classmethod
    def capture(cls, bundle, preprocessing_adapter) -> "RuntimeIntegrityState":
        return cls(
            model_weight_file_hash=sha256_file(bundle.root / "weights.npz"),
            parameter_state_hash=parameter_state_hash(bundle.network),
            preprocessing_state_file_hash=sha256_file(bundle.root / "preprocessing_state.json"),
            preprocessing_runtime_state_hash=preprocessing_adapter.state_hash,
            bundle_manifest_hash=sha256_file(bundle.root / "bundle_manifest.json"),
            artifact_hash_manifest_hash=sha256_file(bundle.root / "artifact_hashes.json"),
        )

    def assert_runtime_unchanged(self, bundle, preprocessing_adapter) -> None:
        if parameter_state_hash(bundle.network) != self.parameter_state_hash:
            raise RuntimeError("inference modified model weights or biases")
        if preprocessing_adapter.state_hash != self.preprocessing_runtime_state_hash:
            raise RuntimeError("inference modified frozen preprocessing state")
