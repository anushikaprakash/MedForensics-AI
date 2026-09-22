"""Deterministic baseline artifact serialization and integrity verification."""

import json
from pathlib import Path

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.preprocessing.artifact_io import write_deterministic_npz, write_json


def write_and_verify_json(path, value):
    write_json(path, value)
    digest = sha256_file(Path(path))
    if digest != sha256_file(Path(path)):
        raise RuntimeError("JSON artifact hash verification failed")
    return digest


def write_and_verify_weights(path, weights, biases):
    digest = write_deterministic_npz(path, {"biases": biases, "weights": weights})
    if digest != sha256_file(Path(path)):
        raise RuntimeError("weight artifact hash verification failed")
    return digest


def verify_hash_manifest(root, hash_manifest):
    base = Path(root)
    declared = json.loads(Path(hash_manifest).read_text(encoding="utf-8"))
    results = {}
    for name, expected in declared["sha256"].items():
        actual = sha256_file(base / name)
        results[name] = actual == expected
    if not all(results.values()):
        raise ValueError(f"baseline artifact integrity failure: {results}")
    return results

