"""Phase 11 comparison plots and research report."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

import numpy as np


def write_plots(output_root: str | Path, results: list[dict], class_names: list[str]) -> list[Path]:
    output = Path(output_root)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mfai-phase11-mpl-") as cache:
        os.environ["MPLCONFIGDIR"] = cache
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        ids = [item["candidate_id"] for item in results]
        paths = []
        for key, ylabel, title, filename in (
            ("validation_macro_f1", "Validation macro F1", "Validation macro F1 by candidate", "validation_macro_f1_by_candidate.png"),
            ("validation_accuracy", "Validation accuracy", "Validation accuracy by candidate", "validation_accuracy_by_candidate.png"),
            ("validation_loss", "Validation cross-entropy", "Validation loss by candidate", "validation_loss_by_candidate.png"),
        ):
            figure, axis = plt.subplots(figsize=(8.0, 4.6))
            axis.bar(ids, [item[key] for item in results])
            axis.set(xlabel="Candidate", ylabel=ylabel, title=title)
            axis.grid(axis="y", alpha=0.25)
            figure.tight_layout()
            path = output / filename
            figure.savefig(path, dpi=150)
            plt.close(figure)
            paths.append(path)

        figure, axis = plt.subplots(figsize=(7.2, 4.8))
        parameters = [item["total_parameters"] for item in results]
        f1_values = [item["validation_macro_f1"] for item in results]
        axis.scatter(parameters, f1_values)
        for candidate_id, x, y in zip(ids, parameters, f1_values, strict=True):
            axis.annotate(candidate_id, (x, y), xytext=(4, 5), textcoords="offset points")
        axis.set(
            xlabel="Total parameters", ylabel="Validation macro F1",
            title="Model complexity vs validation macro F1",
        )
        axis.grid(alpha=0.25)
        figure.tight_layout()
        path = output / "parameter_count_vs_macro_f1.png"
        figure.savefig(path, dpi=150)
        plt.close(figure)
        paths.append(path)

        short_names = ["NORMAL", "AUTH", "NETWORK", "EHR", "FILE", "DEVICE", "AVAIL"]
        positions = np.arange(len(class_names))
        width = 0.8 / len(results)
        figure, axis = plt.subplots(figsize=(11.0, 5.2))
        for index, item in enumerate(results):
            offset = (index - (len(results) - 1) / 2) * width
            axis.bar(
                positions + offset,
                [row["f1"] for row in item["per_class"]],
                width,
                label=item["candidate_id"],
            )
        axis.set_xticks(positions, short_names, rotation=30, ha="right")
        axis.set(ylim=(0, 1.05), ylabel="Validation F1", title="Per-class validation F1 comparison")
        axis.grid(axis="y", alpha=0.25)
        axis.legend(ncol=4)
        figure.tight_layout()
        path = output / "per_class_f1_comparison.png"
        figure.savefig(path, dpi=150)
        plt.close(figure)
        paths.append(path)
    return paths


def _fmt(value) -> str:
    return "N/A" if value is None else f"{value:.12g}"


def write_report(path: str | Path, config: dict, results: list[dict], decision: dict, reproducibility: dict) -> None:
    candidate_rows = "\n".join(
        f"| {item['candidate_id']} | `{item['architecture_text']}` | {item['total_parameters']} | {item['learning_rate']} | {item['batch_size']} | {item['epochs_completed']} | {item['best_epoch']} | {item['validation_loss']:.12g} | {item['validation_accuracy']:.6f} | {item['validation_macro_f1']:.6f} | {item['validation_weighted_f1']:.6f} |"
        for item in results
    )
    candidate_definition_rows = "\n".join(
        f"| {item['candidate_id']} | `{' -> '.join(str(value) for value in item['architecture'])}` | {item['learning_rate']} | {item['batch_size']} | {item['maximum_epochs']} | {item['patience']} | {item['initialization_seed']} | {item['shuffle_seed']} |"
        for item in [config["reference_candidate"], *config["candidates"]]
    )
    class_header = "| Class | " + " | ".join(item["candidate_id"] for item in results) + " |"
    class_rule = "|---|" + "---:|" * len(results)
    class_rows = "\n".join(
        "| `" + results[0]["per_class"][class_id]["class_name"] + "` | "
        + " | ".join(f"{item['per_class'][class_id]['f1']:.6f}" for item in results) + " |"
        for class_id in range(7)
    )
    error_rows = "\n".join(
        f"| {item['candidate_id']} | {item['error_taxonomy']['normal_to_suspicious']} | {item['error_taxonomy']['suspicious_to_normal']} | {item['error_taxonomy']['suspicious_to_wrong_suspicious']} |"
        for item in results
    )
    hard_rows = "\n".join(
        f"| {item['candidate_id']} | {item['hard_negative']['total_hard_negative_count']} | {sum(row['correct_normal_count'] for row in item['hard_negative']['subtypes'])} | {sum(row['false_positive_count'] for row in item['hard_negative']['subtypes'])} |"
        for item in results
    )
    gap_rows = "\n".join(
        f"| {item['candidate_id']} | {item['train_validation_gap']['accuracy_train_minus_validation'] if 'accuracy_train_minus_validation' in item['train_validation_gap'] else item['train_validation_gap']['accuracy_gap_train_minus_validation']:.12g} | {item['train_validation_gap']['macro_f1_train_minus_validation'] if 'macro_f1_train_minus_validation' in item['train_validation_gap'] else item['train_validation_gap']['macro_f1_gap_train_minus_validation']:.12g} | {item['train_validation_gap']['loss_validation_minus_train'] if 'loss_validation_minus_train' in item['train_validation_gap'] else item['train_validation_gap']['loss_gap_validation_minus_train']:.12g} |"
        for item in results
    )
    winner = next(item for item in results if item["candidate_id"] == decision["selected_candidate_id"])
    content = f"""# MFAI-Core Phase 11 Controlled Experiment Report v1

## 1. Objective

Compare one preserved reference and six predeclared alternatives using TRAIN for parameter updates and VALIDATION for early stopping and candidate selection. This is controlled experimentation, not automated search or post-hoc tweaking.

## 2. Why experiments were selected

Phase 10 found A0 validation accuracy and macro F1 of 1.0, zero errors, correct classification of 185 hard negatives, and no classification gap. The experiment therefore tests sensitivity and parsimony rather than claiming to repair an observed defect. Learning rates 0.01/0.1, hidden widths 48/24 and 24/12, and batch sizes 32/128 each change one major factor relative to A0.

## 3. Locked-test policy

The locked final test partition was not loaded for inference, metrics, tuning, selection, error analysis, or confidence analysis. Repeated use of VALIDATION makes it part of development and is exactly why the final test remains locked.

## 4. Frozen baseline/reference

A0 is the unchanged Phase 9 `40 -> 32 -> 16 -> 7` candidate with 1,959 parameters, validation macro F1 1.0, validation loss `6.672033095699426e-05`, and weight hash `03c240441fc001a6591de33b3c8240a36e729d3d4c4842b010c9ff1d74ca8fe3`.

## 5. Predeclared candidate set

| ID | Architecture | LR | Batch | Max epochs | Patience | Init seed | Shuffle seed |
|---|---|---:|---:|---:|---:|---:|---:|
{candidate_definition_rows}

## 6. Common experimental controls

All runs use Dataset v1, identical TRAIN/VALIDATION hashes, preprocessing state, feature order, labels, seed policy, He-normal initialization, our Phase 9 Dense/ReLU/softmax/cross-entropy/backpropagation/gradient-descent engine, patience 30, and minimum delta `1e-5`. Each new candidate starts independently from fresh random parameters; equal seeds do not imply equal arrays for differently shaped architectures.

## 7. Candidate results

| Candidate | Architecture | Parameters | LR | Batch | Epochs | Best epoch | Validation loss | Accuracy | Macro F1 | Weighted F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{candidate_rows}

Macro F1—not accuracy alone—is the primary measure because it gives every canonical class equal weight.

## 8. Per-class comparison

{class_header}
{class_rule}
{class_rows}

## 9. Error taxonomy

| Candidate | NORMAL → suspicious | Suspicious → NORMAL | Suspicious → wrong suspicious |
|---|---:|---:|---:|
{error_rows}

## 10. Hard-negative comparison

Synthetic provenance is used for analysis only and is never a model input.

| Candidate | Hard negatives | Correct NORMAL | False positives |
|---|---:|---:|---:|
{hard_rows}

## 11. Overfitting analysis

| Candidate | Accuracy gap | Macro-F1 gap | Validation-minus-training loss |
|---|---:|---:|---:|
{gap_rows}

Small internal gaps are interpreted cautiously and do not establish external generalization.

## 12. Complexity comparison

The practically equivalent pool was `{', '.join(decision['practically_equivalent_candidate_ids'])}`. The policy then selected the fewest-parameter candidate. Additional capacity is not automatically preferable when macro F1 is practically equivalent.

## 13. Selected candidate

Selected `{winner['candidate_id']}` with architecture `{winner['architecture_text']}`, {winner['total_parameters']} parameters, validation macro F1 `{winner['validation_macro_f1']}`, and loss `{winner['validation_loss']}`. The exact frozen rule was: {decision['rule_applied']}.

## 14. Reproducibility

Selected-candidate repeat status: `{reproducibility['passed']}`. History `{reproducibility['training_history_identical']}`, best epoch `{reproducibility['best_epoch_identical']}`, stopping epoch `{reproducibility['stopping_epoch_identical']}`, weights `{reproducibility['weights_identical']}`, validation predictions `{reproducibility['validation_predictions_identical']}`, metrics `{reproducibility['validation_metrics_identical']}`, and deterministic core artifact hashes `{reproducibility['artifact_hashes_identical']}`.

## 15. Limitations

- Dataset v1 is synthetic and templated with documented shortcut risk.
- Only six new candidates and one primary seed were examined.
- VALIDATION was reused across candidates and is now part of model development.
- The locked final test remains untouched.
- Softmax scores are not necessarily calibrated probabilities.
- The promoted artifact is an optimized research candidate, not a final production release.
- No clinical, legal, forensic-proof, or real-hospital validity claim is supported.

## How I can explain Phase 11 to my professor

I did not randomly keep changing the model until the accuracy looked good. I first defined a small set of experiments and a fixed selection rule. Each candidate started from new random weights and was trained using the same training dataset. I compared them only on validation data. The final test set remained untouched so that later we can measure the chosen model fairly on data that never influenced development.
"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="\n")
