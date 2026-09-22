"""Attribution formatting, entity aggregation, and method-agreement mathematics."""

from __future__ import annotations

import numpy as np

from .occlusion import FeatureGroup


def display_strengths(attributions) -> np.ndarray:
    values = np.asarray(attributions, dtype=np.float64)
    if values.ndim != 1 or not np.isfinite(values).all():
        raise ValueError("display attribution must be one finite vector")
    total = float(np.abs(values).sum())
    return np.zeros_like(values) if total == 0.0 else np.abs(values) / total


def top_signed_features(
    feature_names: list[str], values, descriptions: dict[str, str], *, positive_k: int, negative_k: int
) -> dict:
    attributions = np.asarray(values, dtype=np.float64)
    if attributions.shape != (len(feature_names),) or not np.isfinite(attributions).all():
        raise ValueError("feature-attribution vector does not match feature names")
    if set(feature_names) != set(descriptions) or positive_k < 0 or negative_k < 0:
        raise ValueError("feature descriptions or top-k settings are invalid")
    strengths = display_strengths(attributions)
    positive = [index for index, value in enumerate(attributions) if value > 0.0]
    negative = [index for index, value in enumerate(attributions) if value < 0.0]
    positive.sort(key=lambda index: (-attributions[index], index))
    negative.sort(key=lambda index: (attributions[index], index))

    def item(index: int) -> dict:
        return {
            "feature": feature_names[index],
            "index": index,
            "raw_attribution": float(attributions[index]),
            "display_strength": float(strengths[index]),
            "description": descriptions[feature_names[index]],
        }

    return {
        "top_positive_features": [item(index) for index in positive[:positive_k]],
        "top_negative_features": [item(index) for index in negative[:negative_k]],
    }


def comparable_gradient_entities(
    feature_names: list[str], values, groups: tuple[FeatureGroup, ...], individual_indices: set[int]
) -> dict[str, float]:
    raw = np.asarray(values, dtype=np.float64)
    if raw.shape != (len(feature_names),) or not np.isfinite(raw).all():
        raise ValueError("gradient entity attribution is invalid")
    result = {feature_names[index]: float(raw[index]) for index in sorted(individual_indices)}
    for group in groups:
        if group.occlusion_suitable:
            result[f"group:{group.name}"] = float(raw[list(group.indices)].sum())
    return result


def comparable_occlusion_entities(
    feature_names: list[str], individual: dict, grouped: dict
) -> dict[str, float]:
    result = {
        feature_names[item["index"]]: float(item["effect"])
        for item in individual["effects"]
    }
    result.update(
        {f"group:{item['group']}": float(item["effect"]) for item in grouped["effects"]}
    )
    return result


def top_absolute_entities(values: dict[str, float], k: int) -> list[str]:
    if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
        raise ValueError("agreement top-k must be a positive integer")
    if any(not isinstance(name, str) or not np.isfinite(value) for name, value in values.items()):
        raise ValueError("agreement entities must be finite named values")
    return [
        name
        for name, _ in sorted(values.items(), key=lambda item: (-abs(item[1]), item[0]))[:k]
    ]


def ranking_agreement(first: list[str], second: list[str]) -> dict:
    left, right = set(first), set(second)
    union = left | right
    overlap = left & right
    return {
        "overlap_count": len(overlap),
        "jaccard_similarity": float(len(overlap) / len(union)) if union else 1.0,
        "overlapping_entities": sorted(overlap),
    }
