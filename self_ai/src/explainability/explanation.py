"""Structured, deterministic, validation-safe MFAI-Core explanation records."""

from __future__ import annotations

import numpy as np

from .attribution import (
    comparable_gradient_entities,
    comparable_occlusion_entities,
    ranking_agreement,
    top_absolute_entities,
    top_signed_features,
)
from .gradient_x_input import gradient_x_input
from .input_gradient import input_gradient
from .occlusion import (
    build_feature_groups,
    grouped_occlusion_effects,
    individual_reference_values,
    occlusion_effects,
)
from .provenance import (
    attach_prediction_record_hash,
    build_prediction_provenance,
    deterministic_prediction_id,
)
from .validators import validated_inputs


def explain_validation_sample(
    bundle,
    sample,
    *,
    sample_identifier: str,
    prediction_timestamp: str,
    validation_index: int | None = None,
    dataset_split: str = "validation",
) -> dict:
    """Explain one synthetic research sample without parameter/input mutation."""
    X, single = validated_inputs(sample, bundle.network.architecture.input_features)
    if not single:
        raise ValueError("an explanation record requires exactly one sample")
    original = np.array(X, copy=True)
    forward = bundle.network.forward(X)
    class_id = int(np.argmax(forward.probabilities[0]))
    class_name = bundle.network.label_map.names[class_id]
    feature_names = [item["name"] for item in bundle.feature_order["features"]]
    config = bundle.explanation_config
    descriptions = config["feature_descriptions"]
    groups = build_feature_groups(feature_names, config["feature_groups"])
    gradients = input_gradient(bundle.network, X[0], class_id)
    grad_input = gradient_x_input(X[0], gradients)
    references = individual_reference_values(feature_names, bundle.preprocessing_state, groups)
    individual = occlusion_effects(bundle.network, X[0], class_id, references)
    grouped = grouped_occlusion_effects(bundle.network, X[0], class_id, groups)
    top = top_signed_features(
        feature_names,
        grad_input,
        descriptions,
        positive_k=config["top_k_positive"],
        negative_k=config["top_k_negative"],
    )
    for item in top["top_positive_features"] + top["top_negative_features"]:
        item["value"] = float(X[0, item["index"]])

    gradient_entities = comparable_gradient_entities(
        feature_names, grad_input, groups, set(references)
    )
    occlusion_entities = comparable_occlusion_entities(feature_names, individual, grouped)
    agreement_k = config["agreement_top_k"]
    gradient_ranking = top_absolute_entities(gradient_entities, agreement_k)
    occlusion_ranking = top_absolute_entities(occlusion_entities, agreement_k)
    agreement = ranking_agreement(gradient_ranking, occlusion_ranking)
    occlusion_ranked = sorted(
        occlusion_entities.items(), key=lambda item: (-abs(item[1]), item[0])
    )[:agreement_k]
    prediction_id = deterministic_prediction_id(
        model_weight_hash=bundle.bundle_manifest["weight_hash"],
        dataset_split=dataset_split,
        sample_identifier=sample_identifier,
        explanation_version=config["explanation_version"],
    )
    provenance = build_prediction_provenance(
        bundle, prediction_id=prediction_id, prediction_timestamp=prediction_timestamp
    )
    record = {
        "dataset_split": dataset_split,
        "synthetic": True,
        "validation_index": validation_index,
        "prediction": {
            "class_id": class_id,
            "class_name": class_name,
            "top_softmax_score": float(forward.probabilities[0, class_id]),
            "predicted_class_logit": float(forward.logits[0, class_id]),
            "softmax_interpretation": "Model score; not automatically a calibrated probability.",
        },
        "explanation": {
            "method": "predicted_class_logit_gradient_x_input_plus_safe_occlusion",
            "score_target": "predicted_class_logit",
            "input_gradient": [float(value) for value in gradients],
            "gradient_x_input": [float(value) for value in grad_input],
            **top,
            "top_occlusion_effects": [
                {"entity": name, "effect": float(value)} for name, value in occlusion_ranked
            ],
            "occlusion_unavailable": grouped["unavailable"],
            "agreement": {
                "top_k": agreement_k,
                "gradient_x_input_entities": gradient_ranking,
                "occlusion_entities": occlusion_ranking,
                **agreement,
                "interpretation": "Different methods measure different local behavior; disagreement is diagnostic, not automatically a failure.",
            },
            "causal_claim": False,
        },
        "provenance": provenance,
        "safety": {
            "investigator_assistance_only": True,
            "forensic_proof": False,
            "causal_explanation": False,
            "warning": "This explains model behavior, not guilt, intent, negligence, harm, liability, diagnosis, or forensic truth.",
        },
    }
    if not np.array_equal(X, original):
        raise RuntimeError("explanation modified the supplied sample")
    return attach_prediction_record_hash(record)
