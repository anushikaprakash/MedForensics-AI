"""Phase 12 integrity and explainability Markdown reports."""

from __future__ import annotations

from pathlib import Path


def _fmt(value) -> str:
    return f"{value:.12g}" if isinstance(value, float) else str(value)


def write_integrity_report(path: str | Path, bundle, diagnostic: dict) -> None:
    manifest = bundle.bundle_manifest
    hashes = bundle.artifact_hashes["sha256"]
    corruption = diagnostic["corruption_test_results"]
    lines = [
        "# MFAI-Core Model Integrity and Provenance Report v1",
        "",
        "## 1. Selected Phase 11 candidate",
        "",
        f"Candidate `{manifest['source_candidate_id']}` was selected by the frozen Phase 11 validation-only rule. Its copied weight SHA-256 is `{manifest['weight_hash']}`.",
        "",
        "## 2. Version contract",
        "",
        f"- Bundle: `{manifest['bundle_version']}`",
        f"- Model: `{manifest['model_version']}`",
        f"- Architecture: `{manifest['architecture_version']}`",
        f"- Dataset: `{manifest['dataset_version']}`",
        f"- Preprocessing: `{manifest['preprocessing_version']}`",
        f"- Feature schema/order: `{manifest['feature_schema_version']}` / `{manifest['feature_order_version']}`",
        f"- Label map: `{manifest['label_map_version']}`",
        f"- Explanation: `{manifest['explanation_version']}`",
        "",
        "## 3. Critical artifact hashes",
        "",
        "| Artifact | SHA-256 |",
        "|---|---|",
    ]
    lines.extend(f"| `{name}` | `{digest}` |" for name, digest in sorted(hashes.items()))
    lines.extend(
        [
            "",
            "## 4. Loader validation rules",
            "",
            "The loader refuses missing files, hash mismatches, malformed JSON, non-finite or wrongly shaped weights, architecture/schema width mismatches, feature-order divergence, preprocessing incompatibility, dataset/version divergence, label incompatibility, an incorrect Phase 11 source candidate, or any unlocked-test/training declaration.",
            "",
            "## 5. Corruption-test results",
            "",
        ]
    )
    lines.extend(f"- `{name}`: `{value}`" for name, value in corruption.items())
    lines.extend(
        [
            "",
            "All corruptions were applied only to temporary copies. The real Phase 11 candidate and Phase 12 bundle were never corrupted.",
            "",
            "## 6. Provenance chain",
            "",
            "```text",
            "Synthetic Hospital Generator",
            "        ↓",
            "Dataset v1 + SHA-256",
            "        ↓",
            "Preprocessing v1 + processed-matrix SHA-256",
            "        ↓",
            "From-scratch training",
            "        ↓",
            "Candidate weights SHA-256",
            "        ↓",
            "Phase 11 validation-only selection",
            "        ↓",
            "Phase 12 explainable model bundle",
            "        ↓",
            "Prediction + explanation + provenance record hash",
            "```",
            "",
            "## 7. Limitations",
            "",
            "Integrity proves byte and contract consistency, not model correctness, real-world validity, malicious intent, causality, or forensic truth. Dataset v1 is synthetic, the bundle is not a production release, and the locked final test remains untouched.",
        ]
    )
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_explainability_report(path: str | Path, bundle, diagnostic: dict, examples: list[dict]) -> None:
    first = examples[0]
    prediction = first["prediction"]
    explanation = first["explanation"]
    lines = [
        "# MFAI-Core Explainability Report v1",
        "",
        "## 1. Why explainability matters",
        "",
        "MFAI-Core is digital-forensic investigator assistance. A local explanation helps a reviewer inspect what the model responded to before relying on its output.",
        "",
        "## 2. What we explain",
        "",
        "Phase 12 explains model behavior, not forensic truth or causality. The target is the predicted-class pre-softmax logit.",
        "",
        "## 3. Input-gradient attribution",
        "",
        "For predicted class `c`, input gradient calculates `∂z_c/∂x_i`. The implementation propagates a one-hot logit derivative backward through the output Dense layer and ReLU masks directly to the input. It never computes an optimizer step.",
        "",
        "## 4. Gradient × input",
        "",
        "Signed local attribution is `a_i = x_i × ∂z_c/∂x_i`. Positive values locally support the logit; negative values locally reduce it; neither is a causal claim. Display strength is `|a_i| / Σ|a|` and is not a probability.",
        "",
        "## 5. Occlusion",
        "",
        "Occlusion effect is `z_c(x) - z_c(x with an eligible feature/group replaced by its frozen reference)`. Binary indicators and normalized counts use documented absence `0`. Reference choice affects the result.",
        "",
        "## 6. Feature groups",
        "",
        "Hour and weekday sine/cosine pairs are changed together to documented valid reference encodings. Severity is changed as one valid one-hot group to `severity_unknown`. The category group has no defensible neutral state, so it is never occluded; gradient methods remain available for those dimensions.",
        "",
        "## 7. Example validation explanations",
        "",
        f"The fixed audit analyzed `{diagnostic['validation_examples_analyzed']}` synthetic validation examples: `{diagnostic['correct_examples']}` correct and `{diagnostic['incorrect_examples']}` incorrect.",
        "",
        f"Example predicted class: `{prediction['class_name']}`; top softmax score `{_fmt(prediction['top_softmax_score'])}`. This example is synthetic validation data.",
        "",
        "Top positive gradient×input features:",
        "",
    ]
    if explanation["top_positive_features"]:
        lines.extend(
            f"- `{item['feature']}`: raw `{_fmt(item['raw_attribution'])}` — {item['description']}"
            for item in explanation["top_positive_features"]
        )
    else:
        lines.append("- None for this local explanation.")
    lines.extend(["", "Top negative gradient×input features:", ""])
    if explanation["top_negative_features"]:
        lines.extend(
            f"- `{item['feature']}`: raw `{_fmt(item['raw_attribution'])}` — {item['description']}"
            for item in explanation["top_negative_features"]
        )
    else:
        lines.append("- None for this local explanation.")
    lines.extend(
        [
            "",
            "## 8. Method agreement",
            "",
            f"Mean top-k Jaccard similarity was `{_fmt(diagnostic['mean_top_k_jaccard'])}`; median was `{_fmt(diagnostic['median_top_k_jaccard'])}`. Mean overlap count was `{_fmt(diagnostic['mean_top_k_overlap'])}`. Different methods measure different local behavior, so low agreement is not automatically a failure.",
            "",
            "## 9. Attribution stability",
            "",
            f"Only the six continuous normalized-count dimensions received deterministic perturbations of `{diagnostic['stability_epsilon']}`. Mean/median top-k Jaccard stability were `{_fmt(diagnostic['mean_stability_jaccard'])}` / `{_fmt(diagnostic['median_stability_jaccard'])}`. This is a narrow local diagnostic, not a robustness certificate.",
            "",
            "## 10. Limitations",
            "",
            "- Explanations are local and method-dependent.",
            "- Attribution is not causal and correlated inputs can share or shift attribution.",
            "- Dataset v1 is synthetic and templated.",
            "- ReLU activation boundaries can change local gradients.",
            "- Softmax scores are not automatically calibrated probabilities.",
            "- Occlusion depends on its reference values and some groups cannot be validly occluded.",
            "- Tiny perturbations can change rankings; the stability diagnostic is limited.",
            "",
            "## 11. Investigator-use policy",
            "",
            "> Explanations help an investigator understand what the model responded to. They do not establish guilt, malicious intent, medical harm, negligence, or legal liability.",
            "",
            "## How I can explain Phase 12 to my professor",
            "",
            "> I did not use SHAP or an external explainability system. I implemented local feature-attribution methods myself. First, I calculate how sensitive the predicted class score is to each input feature. I also test what happens to the prediction score when an input feature is removed or replaced with a reference value. This allows me to show which features influenced the model's behavior. I also hash every model artifact, so the system refuses to load a model if its weights, feature schema, label map or preprocessing configuration has been altered.",
        ]
    )
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
