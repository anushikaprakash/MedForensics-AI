"""Deterministic Phase 10 artifacts, plots, and human-readable report."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

import numpy as np

from self_ai.src.preprocessing.artifact_io import write_json


def write_plots(output_root, result) -> list[Path]:
    output = Path(output_root)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mfai-phase10-mpl-") as cache:
        os.environ["MPLCONFIGDIR"] = cache
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        names = result["class_names"]
        short = ["NORMAL", "AUTH", "NETWORK", "EHR", "FILE", "DEVICE", "AVAIL"]
        confusion = np.asarray(result["validation_metrics"]["confusion_matrix"])
        paths = []

        fig, axis = plt.subplots(figsize=(8.2, 6.5))
        image = axis.imshow(confusion, cmap="Blues")
        axis.set_xticks(range(7), short, rotation=35, ha="right")
        axis.set_yticks(range(7), short)
        axis.set(xlabel="Predicted class", ylabel="True class", title="MFAI-Core validation confusion matrix (counts)")
        for row in range(7):
            for column in range(7):
                axis.text(column, row, str(confusion[row, column]), ha="center", va="center", fontsize=9)
        fig.colorbar(image, ax=axis)
        fig.subplots_adjust(left=0.14, right=0.97, bottom=0.13, top=0.88)
        path = output / "validation_confusion_matrix.png"
        fig.savefig(path, dpi=150)
        plt.close(fig)
        paths.append(path)

        fig, axis = plt.subplots(figsize=(8.2, 4.8))
        axis.bar(short, [item["f1"] for item in result["validation_metrics"]["per_class"]])
        axis.set(ylim=(0, 1.05), ylabel="F1", title="MFAI-Core validation F1 by class")
        axis.tick_params(axis="x", rotation=35)
        axis.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        path = output / "per_class_f1.png"
        fig.savefig(path, dpi=150)
        plt.close(fig)
        paths.append(path)

        correct = result["confidence_arrays"]["correct_top_scores"]
        incorrect = result["confidence_arrays"]["incorrect_top_scores"]
        fig, axis = plt.subplots(figsize=(6.8, 4.6))
        data = [correct] + ([incorrect] if incorrect.size else [])
        labels = ["Correct"] + (["Incorrect"] if incorrect.size else [])
        axis.boxplot(data, tick_labels=labels, showmeans=True)
        axis.set(ylabel="Top softmax score", title="Validation top-score diagnostic: correct vs error")
        if not incorrect.size:
            axis.text(1, 0.2, "No validation errors", ha="center")
        axis.grid(axis="y", alpha=0.25)
        fig.subplots_adjust(left=0.14, right=0.97, bottom=0.13, top=0.88)
        path = output / "confidence_correct_vs_error.png"
        fig.savefig(path, dpi=150)
        plt.close(fig)
        paths.append(path)

        populated = [item for item in result["confidence"]["calibration_bins"] if item["count"]]
        fig, axis = plt.subplots(figsize=(6.8, 5.0))
        axis.plot([0, 1], [0, 1], linestyle="--", color="gray", label="score = empirical accuracy")
        axis.plot(
            [item["mean_softmax_score"] for item in populated],
            [item["empirical_accuracy"] for item in populated],
            marker="o",
            label="Validation bins",
        )
        axis.set(
            xlim=(0, 1), ylim=(0, 1), xlabel="Mean top softmax score",
            ylabel="Empirical accuracy", title="VALIDATION SOFTMAX RELIABILITY DIAGNOSTIC",
        )
        axis.grid(alpha=0.25)
        axis.legend()
        fig.tight_layout()
        path = output / "confidence_reliability_diagram.png"
        fig.savefig(path, dpi=150)
        plt.close(fig)
        paths.append(path)

        metrics = ["accuracy", "macro_precision", "macro_recall", "macro_f1", "weighted_f1"]
        comparison = result["baseline_comparison"]["comparison"]
        positions = np.arange(len(metrics))
        width = 0.25
        fig, axis = plt.subplots(figsize=(9.0, 4.8))
        for offset, model, label in ((-width, "majority", "Majority"), (0, "linear_softmax", "Linear"), (width, "mfai_core", "MFAI-Core")):
            axis.bar(positions + offset, [comparison[name][model] for name in metrics], width, label=label)
        axis.set_xticks(positions, [name.replace("_", " ").title() for name in metrics], rotation=25, ha="right")
        axis.set(ylim=(0, 1.05), ylabel="Validation score", title="Frozen validation baseline comparison")
        axis.grid(axis="y", alpha=0.25)
        axis.legend()
        fig.tight_layout()
        path = output / "baseline_comparison.png"
        fig.savefig(path, dpi=150)
        plt.close(fig)
        paths.append(path)

        margins_correct = result["confidence_arrays"]["correct_margins"]
        margins_incorrect = result["confidence_arrays"]["incorrect_margins"]
        fig, axis = plt.subplots(figsize=(7.2, 4.6))
        axis.hist(margins_correct, bins=20, alpha=0.75, label="Correct")
        if margins_incorrect.size:
            axis.hist(margins_incorrect, bins=20, alpha=0.75, label="Incorrect")
        axis.set(xlabel="Top-score margin", ylabel="Validation samples", title="Validation prediction-margin distribution")
        axis.grid(alpha=0.25)
        axis.legend()
        fig.tight_layout()
        path = output / "validation_margin_distribution.png"
        fig.savefig(path, dpi=150)
        plt.close(fig)
        paths.append(path)
    return paths


def _fmt(value) -> str:
    return "N/A (no samples)" if value is None else f"{value:.12g}"


def write_report(path, result) -> None:
    metrics = result["validation_metrics"]
    per_class = "\n".join(
        f"| `{item['class_name']}` | {item['support']} | {item['true_positives']} | {item['false_positives']} | {item['false_negatives']} | {item['true_negatives']} | {item['precision']:.6f} | {item['recall']:.6f} | {item['f1']:.6f} | {item['false_positive_rate']:.6f} | {item['false_negative_rate']:.6f} |"
        for item in metrics["per_class"]
    )
    confusion = "\n".join("| " + " | ".join(str(value) for value in row) + " |" for row in metrics["confusion_matrix"])
    pairs = result["confusion_pairs"]
    pair_text = "No off-diagonal validation confusion pairs occurred." if not pairs else "\n".join(
        f"- `{item['true_class']}` → `{item['predicted_class']}`: {item['count']} ({item['percentage_of_true_class']:.4f}% of the true class)."
        for item in pairs[:10]
    )
    false_negatives = "\n".join(
        f"- `{item['class_name']}`: {item['false_negative_count']} FN; rate {item['false_negative_rate']:.6f}; most common wrong class {item['most_common_wrong_class'] or 'none'}; predicted NORMAL {item['predicted_normal_count']}."
        for item in result["false_negatives"]
    )
    hard = "\n".join(
        f"- `{item['subtype']}`: {item['sample_count']} samples; {item['correct_normal_count']} correct NORMAL; {item['false_positive_count']} false positives ({item['false_positive_percentage']:.4f}%)."
        for item in result["hard_negatives"]["subtypes"]
    )
    confidence = result["confidence"]
    bins = "\n".join(
        f"| {item['bin']} | {item['count']} | {item['correct_count']} | {item['incorrect_count']} | {_fmt(item['mean_softmax_score'])} | {_fmt(item['empirical_accuracy'])} | {_fmt(item['gap'])} |"
        for item in confidence["calibration_bins"]
    )
    baseline = "\n".join(
        f"| {name.replace('_', ' ').title()} | {values['majority']:.6f} | {values['linear_softmax']:.6f} | {values['mfai_core']:.6f} |"
        for name, values in result["baseline_comparison"]["comparison"].items()
    )
    subgroups = "\n".join(
        f"| `{item['feature']}` | {item['group']} | {item['sample_count']} | {_fmt(item['accuracy'])} | {_fmt(item['macro_f1'])} | {_fmt(item['error_rate'])} |"
        for item in result["subgroups"]
    )
    shortcuts = "\n".join(
        f"| `{item['feature']}` | {item['group']} | {item['sample_count']} | {_fmt(item['accuracy'])} | {_fmt(item['macro_f1'])} | {_fmt(item['error_rate'])} |"
        for item in result["shortcut_subsets"]
    )
    high_errors = confidence["high_confidence_errors"]
    high_text = "None; the candidate made zero validation errors." if not high_errors else "\n".join(
        f"- `{item['sample_id']}`: {item['true_class']} → {item['predicted_class']}, top score {item['top_softmax_score']:.6f}."
        for item in high_errors
    )
    gaps = result["train_validation_gap"]
    fp = result["false_positives"]
    content = f"""# MFAI Validation Evaluation Report v1

## 1. Objective

Phase 10 scientifically evaluates the frozen Phase 9 MFAI-Core candidate. It performs inference and diagnostics only; it does not teach, tune, calibrate, or update the model.

## 2. Model provenance

The `1.0.0-phase9-candidate` model was trained from random initialization using only our synthetic dataset, NumPy, and our own forward, loss, backpropagation, optimizer, and metric implementations. Its evaluated architecture is 40 → 32 → 16 → 7 and its SHA-256 weight hash is `{result['weight_hash_before']}`.

## 3. Evaluation dataset

TRAIN ({result['training_sample_count']:,} samples) is used only to recompute frozen-candidate train metrics for the train–validation gap. VALIDATION ({result['validation_sample_count']:,} samples) is the sole Phase 10 diagnostic partition. Raw synthetic VALIDATION provenance is used only for offline analysis and is not a model input.

## 4. Locked test policy

The locked final test set was not used for inference, metric calculation, tuning, calibration, or error analysis in Phase 10.

## 5. Overall validation metrics

Validation loss is `{metrics['loss']:.12g}`; accuracy `{metrics['accuracy']:.12g}`; macro precision `{metrics['macro_precision']:.12g}`; macro recall `{metrics['macro_recall']:.12g}`; macro F1 `{metrics['macro_f1']:.12g}`; weighted F1 `{metrics['weighted_f1']:.12g}`. All differences from stored Phase 9 metrics are within the frozen `{result['metric_tolerance']}` tolerance: `{result['phase9_consistency']['match']}`.

## 6. Per-class performance

| Class | Support | TP | FP | FN | TN | Precision | Recall | F1 | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{per_class}

All classes tie on precision, recall, and F1. This is reported as a tie, not as a uniquely “best” class.

## 7. Confusion matrix

Rows are true labels and columns are predicted labels, in canonical class-ID order 0–6.

| 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---:|---:|---:|---:|---:|---:|---:|
{confusion}

## 8. Major confusion pairs

{pair_text}

## 9. False-negative analysis

{false_negatives}

These are synthetic validation outcomes and are not evidence of real-world harm.

## 10. False-positive analysis

There are {fp['normal_sample_count']} NORMAL samples, {fp['normal_to_suspicious_count']} NORMAL→suspicious predictions, and a NORMAL false-alarm rate of {fp['false_positive_rate_among_normal']:.6f}. The most frequent suspicious false alarm is {fp['most_frequent_suspicious_false_alarm'] or 'none'}.

## 11. Hard-negative behavior

The explicit synthetic `hard_negative` role contains {result['hard_negatives']['total_hard_negative_count']} validation samples. PROVENANCE IS NOT A MODEL INPUT.

{hard}

## 12. Confidence diagnostics

Correct top scores: mean {_fmt(confidence['correct_top_scores']['mean'])}, median {_fmt(confidence['correct_top_scores']['median'])}. Incorrect top scores: mean {_fmt(confidence['incorrect_top_scores']['mean'])}, median {_fmt(confidence['incorrect_top_scores']['median'])}. Overall range: {confidence['overall_min_top_score']:.12g}–{confidence['overall_max_top_score']:.12g}. Correct margins: mean {_fmt(confidence['correct_margins']['mean'])}, median {_fmt(confidence['correct_margins']['median'])}; incorrect margins are unavailable because there were no errors. Low-margin frequency below {confidence['low_margin_threshold']}: {confidence['low_margin_frequency']:.6f}.

| Fixed bin | Count | Correct | Incorrect | Mean top score | Empirical accuracy | Gap |
|---|---:|---:|---:|---:|---:|---:|
{bins}

Validation ECE is `{confidence['expected_calibration_error']:.12g}`. This is a diagnostic of softmax-score behavior; softmax scores are not automatically calibrated probabilities and no calibration fitting occurred.

## 13. High-confidence errors

{high_text}

## 14. Baseline comparison

All values use VALIDATION only. Frozen Phase 5 baselines were loaded and were not retrained.

| Metric | Majority | Linear Softmax | MFAI-Core |
|---|---:|---:|---:|
{baseline}

The detailed artifact also reports all seven per-class precision, recall, and F1 differences and uses absolute F1 difference < {result['baseline_comparison']['essentially_unchanged_f1_tolerance']} for “essentially unchanged.”

## 15. Train-validation gap

Train/validation accuracy: {gaps['train_accuracy']:.12g}/{gaps['validation_accuracy']:.12g} (gap {gaps['accuracy_gap_train_minus_validation']:.12g}). Train/validation macro F1: {gaps['train_macro_f1']:.12g}/{gaps['validation_macro_f1']:.12g} (gap {gaps['macro_f1_gap_train_minus_validation']:.12g}). Train/validation loss: {gaps['train_loss']:.12g}/{gaps['validation_loss']:.12g} (gap {gaps['loss_gap_validation_minus_train']:.12g}). The classification gaps are zero and losses are close; this suggests no visible divergence on these internal synthetic partitions, but one run cannot establish generalization.

## 16. Operational subgroup analysis

These are operational subsets of synthetic cybersecurity events, not human demographic groups.

| Feature | Subgroup | N | Accuracy | Macro F1 | Error rate |
|---|---|---:|---:|---:|---:|
{subgroups}

Subset macro F1 is calculated over all seven canonical classes. Where a subset contains fewer classes, absent classes contribute zero under the established metric policy; therefore accuracy, error rate, class coverage, and the machine-readable warning must be read alongside macro F1.

## 17. Shortcut-risk observations

| Feature | Subset | N | Accuracy | Macro F1 | Error rate |
|---|---|---:|---:|---:|---:|
{shortcuts}

Accuracy did not collapse on any reported absent/present subset. Lower subset macro-F1 values reflect incomplete class coverage under the seven-class averaging policy, not observed errors. This is observational only and does not demonstrate causality or robust real-world behavior; perfect internal results remain a strong synthetic-template/shortcut-risk warning.

## 18. Limitations

- The dataset is synthetic, templated, and has limited scenario families.
- Softmax scores are not automatically calibrated probabilities.
- Only one trained architecture and configuration have been evaluated so far.
- Validation findings can influence future experiments, so the final test remains locked.
- Perfect internal performance may reflect generator regularities and feature-label shortcuts.
- Model output is investigator assistance only, not an autonomous forensic conclusion.
- No clinical, patient-safety, legal, real-hospital, or real-world validity conclusion is supported.

## 19. Next phase

Phase 11 may perform a small, controlled, predefined hyperparameter/architecture experiment using TRAIN and VALIDATION only, after explicit authorization. Phase 10 does not begin that experiment.

## How I can explain Phase 10 to my professor

Phase 9 taught the network. Phase 10 does not teach it anything new. I freeze the trained weights and study how well the model behaves on validation data it did not use for parameter updates. I examine the confusion matrix, false positives, false negatives, confidence scores, and class-specific performance. This shows where the model succeeds and where it fails before I perform controlled model experiments.
"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="\n")


__all__ = ["write_json", "write_plots", "write_report"]
