"""Transparent feature and valid-group logit occlusion."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .validators import (
    assert_parameters_unchanged,
    parameter_snapshots,
    validated_class_ids,
    validated_inputs,
)


@dataclass(frozen=True, slots=True)
class FeatureGroup:
    name: str
    indices: tuple[int, ...]
    feature_names: tuple[str, ...]
    occlusion_suitable: bool
    reference_values: tuple[float, ...] | None
    reference_interpretation: str


def build_feature_groups(feature_names: list[str], definitions: list[dict]) -> tuple[FeatureGroup, ...]:
    lookup = {name: index for index, name in enumerate(feature_names)}
    if len(lookup) != len(feature_names):
        raise ValueError("feature names must be unique")
    groups = []
    used: set[int] = set()
    names: set[str] = set()
    for raw in definitions:
        name = raw.get("name")
        members = raw.get("features")
        suitable = raw.get("occlusion_suitable")
        interpretation = raw.get("reference_interpretation")
        if not isinstance(name, str) or not name or name in names:
            raise ValueError("feature-group names must be unique non-empty strings")
        if not isinstance(members, list) or not members or any(member not in lookup for member in members):
            raise ValueError(f"feature group {name!r} has unknown or empty members")
        indices = tuple(lookup[member] for member in members)
        if len(set(indices)) != len(indices) or used.intersection(indices):
            raise ValueError("feature groups must be internally unique and non-overlapping")
        if not isinstance(suitable, bool) or not isinstance(interpretation, str) or not interpretation:
            raise ValueError("feature group suitability and interpretation are required")
        references = raw.get("reference_values")
        if suitable:
            try:
                reference_array = np.asarray(references, dtype=np.float64)
            except (TypeError, ValueError) as exc:
                raise ValueError("suitable feature groups require numeric references") from exc
            if reference_array.shape != (len(indices),) or not np.isfinite(reference_array).all():
                raise ValueError("group reference values must be finite and match group width")
            reference_values = tuple(float(value) for value in reference_array)
        elif references is not None:
            raise ValueError("unsuitable feature groups cannot define fabricated references")
        else:
            reference_values = None
        groups.append(
            FeatureGroup(
                name=name,
                indices=indices,
                feature_names=tuple(members),
                occlusion_suitable=suitable,
                reference_values=reference_values,
                reference_interpretation=interpretation,
            )
        )
        names.add(name)
        used.update(indices)
    return tuple(groups)


def individual_reference_values(
    feature_names: list[str], preprocessing: dict, groups: tuple[FeatureGroup, ...]
) -> dict[int, float]:
    grouped = {index for group in groups for index in group.indices}
    eligible = set(preprocessing.get("binary_features", [])) | set(
        preprocessing.get("count_features", {})
    )
    lookup = {name: index for index, name in enumerate(feature_names)}
    if not eligible.issubset(lookup):
        raise ValueError("preprocessing references unknown features")
    return {
        lookup[name]: 0.0
        for name in sorted(eligible, key=lookup.__getitem__)
        if lookup[name] not in grouped
    }


def occlusion_effects(network, inputs, class_id: int, references: dict[int, float]) -> dict:
    X, single = validated_inputs(inputs, network.architecture.input_features)
    if not single:
        raise ValueError("occlusion explains exactly one sample at a time")
    selected = int(validated_class_ids(class_id, 1, network.architecture.output_classes)[0])
    original_input = np.array(X, copy=True)
    snapshots = parameter_snapshots(network)
    original_score = float(network.forward(X).logits[0, selected])
    effects = []
    for index in sorted(references):
        if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < X.shape[1]:
            raise ValueError("occlusion feature index is invalid")
        reference = references[index]
        if isinstance(reference, bool) or not isinstance(reference, (int, float)) or not np.isfinite(reference):
            raise ValueError("occlusion reference must be a finite number")
        ablated = np.array(X, copy=True)
        ablated[0, index] = float(reference)
        score = float(network.forward(ablated).logits[0, selected])
        effects.append(
            {
                "index": index,
                "reference_value": float(reference),
                "ablated_score": score,
                "effect": original_score - score,
            }
        )
    if not np.array_equal(X, original_input):
        raise RuntimeError("occlusion modified its input")
    assert_parameters_unchanged(network, snapshots)
    return {"original_score": original_score, "effects": effects}


def grouped_occlusion_effects(
    network, inputs, class_id: int, groups: tuple[FeatureGroup, ...]
) -> dict:
    X, single = validated_inputs(inputs, network.architecture.input_features)
    if not single:
        raise ValueError("grouped occlusion explains exactly one sample at a time")
    selected = int(validated_class_ids(class_id, 1, network.architecture.output_classes)[0])
    original_input = np.array(X, copy=True)
    snapshots = parameter_snapshots(network)
    original_score = float(network.forward(X).logits[0, selected])
    effects, unavailable = [], []
    for group in groups:
        if not group.occlusion_suitable:
            unavailable.append(
                {"group": group.name, "reason": group.reference_interpretation}
            )
            continue
        ablated = np.array(X, copy=True)
        ablated[0, list(group.indices)] = np.asarray(group.reference_values, dtype=np.float64)
        score = float(network.forward(ablated).logits[0, selected])
        effects.append(
            {
                "group": group.name,
                "feature_names": list(group.feature_names),
                "reference_values": list(group.reference_values),
                "reference_interpretation": group.reference_interpretation,
                "ablated_score": score,
                "effect": original_score - score,
            }
        )
    if not np.array_equal(X, original_input):
        raise RuntimeError("grouped occlusion modified its input")
    assert_parameters_unchanged(network, snapshots)
    return {"original_score": original_score, "effects": effects, "unavailable": unavailable}
