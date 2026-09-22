"""Temporary-copy corruption probes for the strict explainable-bundle loader."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile

from .model_bundle import BundleIntegrityError, load_verified_bundle


CORRUPTION_TARGETS = {
    "corrupted_weights_rejected": "weights.npz",
    "corrupted_architecture_rejected": "architecture.json",
    "corrupted_feature_schema_rejected": "feature_schema.json",
    "corrupted_feature_order_rejected": "feature_order.json",
    "corrupted_preprocessing_rejected": "preprocessing_state.json",
    "corrupted_label_map_rejected": "label_map.json",
}


def _alter_one_byte(path: Path) -> None:
    content = bytearray(path.read_bytes())
    if not content:
        raise ValueError("cannot corrupt an empty artifact")
    index = len(content) // 2
    content[index] ^= 1
    path.write_bytes(content)


def run_corruption_checks(bundle_root: str | Path) -> dict:
    bundle = Path(bundle_root)
    load_verified_bundle(bundle)
    results = {"valid_bundle_accepted": True}
    for check, relative in CORRUPTION_TARGETS.items():
        with tempfile.TemporaryDirectory(prefix="mfai_phase12_corruption_") as temp:
            copy = Path(temp) / "bundle"
            shutil.copytree(bundle, copy)
            _alter_one_byte(copy / relative)
            try:
                load_verified_bundle(copy)
            except BundleIntegrityError:
                results[check] = True
            else:
                results[check] = False
    results["passed"] = all(results.values())
    return results
