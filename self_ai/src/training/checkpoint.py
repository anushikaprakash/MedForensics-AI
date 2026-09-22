"""Transparent deterministic parameter/checkpoint serialization and verification."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.neural_network.architecture import NeuralArchitecture
from self_ai.src.neural_network.parameters import DenseParameters
from self_ai.src.preprocessing.artifact_io import write_deterministic_npz, write_json

from .exceptions import CheckpointError


def parameter_arrays(parameters) -> dict[str, np.ndarray]:
    arrays: dict[str, np.ndarray] = {}
    for parameter in parameters:
        arrays[f"{parameter.layer_name}__weights"] = np.asarray(parameter.weights)
        arrays[f"{parameter.layer_name}__biases"] = np.asarray(parameter.biases)
    return arrays


def copy_parameters(parameters) -> tuple[DenseParameters, ...]:
    return tuple(
        DenseParameters(
            parameter.weights,
            parameter.biases,
            parameter.input_size,
            parameter.output_size,
            parameter.layer_name,
        )
        for parameter in parameters
    )


def assign_parameters(target_parameters, source_parameters) -> None:
    targets = tuple(target_parameters)
    sources = tuple(source_parameters)
    if len(targets) != len(sources):
        raise CheckpointError("source and target parameter counts differ")
    for target, source in zip(targets, sources, strict=True):
        if (
            target.layer_name != source.layer_name
            or target.weights.shape != source.weights.shape
            or target.biases.shape != source.biases.shape
        ):
            raise CheckpointError("source and target parameter contracts differ")
    for target, source in zip(targets, sources, strict=True):
        target.weights[...] = source.weights
        target.biases[...] = source.biases


def write_parameter_file(path: str | Path, parameters) -> str:
    return write_deterministic_npz(path, parameter_arrays(parameters))


def load_parameter_file(path: str | Path, architecture: NeuralArchitecture) -> tuple[DenseParameters, ...]:
    expected_names = {
        item
        for layer in architecture.layers
        for item in (f"{layer.name}__weights", f"{layer.name}__biases")
    }
    try:
        with np.load(path, allow_pickle=False) as artifact:
            if set(artifact.files) != expected_names:
                raise CheckpointError("checkpoint arrays do not match the architecture")
            return tuple(
                DenseParameters(
                    artifact[f"{layer.name}__weights"],
                    artifact[f"{layer.name}__biases"],
                    layer.input_size,
                    layer.output_size,
                    layer.name,
                )
                for layer in architecture.layers
            )
    except CheckpointError:
        raise
    except (OSError, ValueError, KeyError) as exc:
        raise CheckpointError(f"could not safely load parameter file: {path}") from exc


def save_best_checkpoint(
    directory: str | Path,
    parameters,
    architecture: NeuralArchitecture,
    *,
    epoch: int,
    validation_loss: float,
    dataset_version: str,
    training_config_hash: str,
) -> dict[str, object]:
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    weights_path = root / "best_checkpoint.npz"
    metadata_path = root / "best_checkpoint_metadata.json"
    digest = write_parameter_file(weights_path, parameters)
    metadata = {
        "checkpoint_type": "best_validation_loss",
        "epoch": int(epoch),
        "validation_loss": float(validation_loss),
        "architecture_version": architecture.version,
        "dataset_version": dataset_version,
        "feature_schema_version": architecture.feature_schema_version,
        "label_map_version": architecture.label_map_version,
        "training_config_hash": training_config_hash,
        "parameter_file": weights_path.name,
        "parameter_file_sha256": digest,
    }
    write_json(metadata_path, metadata)
    metadata["metadata_file_sha256"] = sha256_file(metadata_path)
    return metadata


def load_best_checkpoint(
    directory: str | Path,
    architecture: NeuralArchitecture,
    *,
    expected_training_config_hash: str,
) -> tuple[tuple[DenseParameters, ...], dict[str, object]]:
    root = Path(directory)
    metadata_path = root / "best_checkpoint_metadata.json"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CheckpointError("checkpoint metadata is missing or malformed") from exc
    if metadata.get("architecture_version") != architecture.version:
        raise CheckpointError("checkpoint architecture version is incompatible")
    if metadata.get("feature_schema_version") != architecture.feature_schema_version:
        raise CheckpointError("checkpoint feature schema is incompatible")
    if metadata.get("label_map_version") != architecture.label_map_version:
        raise CheckpointError("checkpoint label map is incompatible")
    if metadata.get("training_config_hash") != expected_training_config_hash:
        raise CheckpointError("checkpoint training configuration hash is incompatible")
    weights_path = root / str(metadata.get("parameter_file", ""))
    expected_hash = metadata.get("parameter_file_sha256")
    if not isinstance(expected_hash, str) or sha256_file(weights_path) != expected_hash:
        raise CheckpointError("checkpoint parameter hash verification failed")
    return load_parameter_file(weights_path, architecture), metadata
