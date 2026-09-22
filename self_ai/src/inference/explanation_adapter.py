"""Assemble compact runtime explanations from the Phase 12 local methods."""

from __future__ import annotations

import numpy as np

from self_ai.src.explainability.attribution import (
    comparable_gradient_entities,
    comparable_occlusion_entities,
    ranking_agreement,
    top_absolute_entities,
    top_signed_features,
)
from self_ai.src.explainability.gradient_x_input import gradient_x_input
from self_ai.src.explainability.input_gradient import input_gradient
from self_ai.src.explainability.occlusion import (
    build_feature_groups,
    grouped_occlusion_effects,
    individual_reference_values,
    occlusion_effects,
)


def assemble_local_explanation(
    bundle,
    processed_vector,
    *,
    class_id: int,
    top_k: int,
    include_full_technical_attribution: bool,
) -> dict:
    feature_names = [item["name"] for item in bundle.feature_order["features"]]
    vector = np.asarray(processed_vector, dtype=np.float64)
    if vector.shape != (len(feature_names),) or not np.isfinite(vector).all():
        raise ValueError("explanation requires one finite canonical feature vector")
    config = bundle.explanation_config
    groups = build_feature_groups(feature_names, config["feature_groups"])
    gradients = input_gradient(bundle.network, vector, class_id)
    grad_input = gradient_x_input(vector, gradients)
    references = individual_reference_values(feature_names, bundle.preprocessing_state, groups)
    individual = occlusion_effects(bundle.network, vector, class_id, references)
    grouped = grouped_occlusion_effects(bundle.network, vector, class_id, groups)
    top = top_signed_features(
        feature_names,
        grad_input,
        config["feature_descriptions"],
        positive_k=min(top_k, config["top_k_positive"]),
        negative_k=min(top_k, config["top_k_negative"]),
    )
    for item in top["top_positive_features"] + top["top_negative_features"]:
        item["value"] = float(vector[item["index"]])
    gradient_entities = comparable_gradient_entities(feature_names, grad_input, groups, set(references))
    occlusion_entities = comparable_occlusion_entities(feature_names, individual, grouped)
    agreement_k = min(top_k, config["agreement_top_k"])
    gradient_ranking = top_absolute_entities(gradient_entities, agreement_k)
    occlusion_ranking = top_absolute_entities(occlusion_entities, agreement_k)
    agreement = ranking_agreement(gradient_ranking, occlusion_ranking)
    ranked_occlusion = sorted(
        occlusion_entities.items(), key=lambda item: (-abs(item[1]), item[0])
    )[:agreement_k]
    result = {
        "available": True,
        "method": "predicted_class_logit_gradient_x_input_plus_safe_occlusion",
        "score_target": "predicted_class_logit",
        "predicted_class_id": int(class_id),
        "predicted_class_name": bundle.network.label_map.names[class_id],
        "top_supporting_features": top["top_positive_features"],
        "top_opposing_features": top["top_negative_features"],
        "top_occlusion_effects": [
            {"entity": name, "effect": float(value)} for name, value in ranked_occlusion
        ],
        "occlusion_unavailable": grouped["unavailable"],
        "agreement": {
            "top_k": agreement_k,
            "gradient_x_input_entities": gradient_ranking,
            "occlusion_entities": occlusion_ranking,
            **agreement,
            "interpretation": "Different local methods can disagree; this is diagnostic, not proof.",
        },
        "investigator_assistance_only": True,
        "causal_claim": False,
    }
    if include_full_technical_attribution:
        result["technical_diagnostic"] = {
            "input_gradient": [float(value) for value in gradients],
            "gradient_x_input": [float(value) for value in grad_input],
        }
    return result


def unavailable_explanation() -> dict:
    return {
        "available": False,
        "reason": "Explanation generation was disabled by the frozen runtime configuration or call.",
        "investigator_assistance_only": True,
        "causal_claim": False,
    }
