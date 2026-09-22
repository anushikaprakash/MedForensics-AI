"""Phase 9 candidate artifact and plot helpers."""

from __future__ import annotations

import json
import os
from pathlib import Path

from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.preprocessing.artifact_io import write_json

from .checkpoint import write_parameter_file


def write_json_verified(path: str | Path, value) -> str:
    target = Path(path)
    write_json(target, value)
    digest = sha256_file(target)
    if sha256_file(target) != digest:
        raise RuntimeError(f"JSON artifact verification failed: {target}")
    return digest


def write_text_verified(path: str | Path, text: str) -> str:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    digest = sha256_file(target)
    if sha256_file(target) != digest:
        raise RuntimeError(f"text artifact verification failed: {target}")
    return digest


def write_candidate_hash_manifest(candidate_root: str | Path, names: list[str]) -> dict[str, object]:
    root = Path(candidate_root)
    hashes = {name: sha256_file(root / name) for name in names}
    value = {
        "algorithm": "SHA-256",
        "scope": "Phase 9 candidate files; manifest excludes itself to avoid circularity",
        "sha256": hashes,
    }
    write_json(root / "artifact_hashes.json", value)
    return value


def verify_candidate_hash_manifest(candidate_root: str | Path) -> dict[str, bool]:
    root = Path(candidate_root)
    declared = json.loads((root / "artifact_hashes.json").read_text(encoding="utf-8"))
    results = {
        name: sha256_file(root / name) == digest
        for name, digest in declared["sha256"].items()
    }
    if not all(results.values()):
        raise ValueError(f"candidate artifact integrity failure: {results}")
    return results


def write_training_plots(history: list[dict[str, object]], output_root: str | Path) -> list[Path]:
    """Create restrained loss, accuracy, and validation macro-F1 plots."""
    cache = Path(output_root) / ".matplotlib-cache"
    cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache.resolve()))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    root = Path(output_root)
    root.mkdir(parents=True, exist_ok=True)
    epochs = [item["epoch"] for item in history]
    plots = []

    fig, axis = plt.subplots(figsize=(7.2, 4.5))
    axis.plot(epochs, [item["training_loss"] for item in history], label="Training loss")
    axis.plot(epochs, [item["validation_loss"] for item in history], label="Validation loss")
    axis.set(xlabel="Epoch", ylabel="Cross-entropy", title="MFAI-Core Phase 9 loss")
    axis.grid(alpha=0.25)
    axis.legend()
    fig.tight_layout()
    path = root / "loss_curve.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    plots.append(path)

    fig, axis = plt.subplots(figsize=(7.2, 4.5))
    axis.plot(epochs, [item["training_accuracy"] for item in history], label="Training accuracy")
    axis.plot(epochs, [item["validation_accuracy"] for item in history], label="Validation accuracy")
    axis.set(xlabel="Epoch", ylabel="Accuracy", title="MFAI-Core Phase 9 accuracy")
    axis.grid(alpha=0.25)
    axis.legend()
    fig.tight_layout()
    path = root / "accuracy_curve.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    plots.append(path)

    fig, axis = plt.subplots(figsize=(7.2, 4.5))
    axis.plot(epochs, [item["validation_macro_f1"] for item in history])
    axis.set(
        xlabel="Epoch",
        ylabel="Validation macro F1",
        title="MFAI-Core Phase 9 validation macro F1",
    )
    axis.grid(alpha=0.25)
    fig.tight_layout()
    path = root / "validation_macro_f1_curve.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    plots.append(path)
    return plots


__all__ = [
    "write_candidate_hash_manifest",
    "write_json_verified",
    "write_parameter_file",
    "write_text_verified",
    "write_training_plots",
    "verify_candidate_hash_manifest",
]
