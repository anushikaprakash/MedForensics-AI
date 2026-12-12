"""Frozen research contracts for MFAI-Core V4.2."""

from __future__ import annotations

from self_ai.v4_1.contracts import ACTIVE_FEATURES


MODEL_NAME = "MFAI-Core V4.2 Cross-Domain Sequence Intelligence"
MODEL_VERSION = "4.2.0-research"
FEATURE_COUNT = len(ACTIVE_FEATURES)
SEQUENCE_LENGTH = 32
DOMAINS = ("MERIDIAN", "LANL", "JUICE")

# These are masked only by the feature-ablation experiments.  The final
# contract keeps all governed inputs because healthcare-specific evidence is
# still useful for Stage 2 once Stage 1 has decided that a sequence is
# suspicious.
HEALTHCARE_SPECIFIC = (
    "category_medical_device",
    "category_ehr_access",
    "category_configuration_change",
    "configuration_change_indicator",
    "availability_failure_indicator",
)
TEMPORAL_BEHAVIORAL = tuple(ACTIVE_FEATURES[13:28])
SAFE_EVENT_CATEGORIES = tuple(ACTIVE_FEATURES[:7]) + tuple(ACTIVE_FEATURES[28:35])
RELATIONAL_CONTEXT = tuple(ACTIVE_FEATURES[35:39])

FEATURE_SUBSETS = {
    "A_current_39": tuple(ACTIVE_FEATURES),
    "B_temporal_behavioral": TEMPORAL_BEHAVIORAL,
    "C_temporal_safe_categories": TEMPORAL_BEHAVIORAL + SAFE_EVENT_CATEGORIES,
    "D_temporal_relational": TEMPORAL_BEHAVIORAL + RELATIONAL_CONTEXT,
    "E_without_healthcare_categories": tuple(
        name for name in ACTIVE_FEATURES if name not in HEALTHCARE_SPECIFIC
    ),
    "F_healthcare_mask_regularization": tuple(ACTIVE_FEATURES),
    "G_random_feature_masking": tuple(ACTIVE_FEATURES),
}

FINAL_GENERATOR_SEEDS = {
    "MERIDIAN_V42_FINAL": 4_202_611,
    "JUICE_V42_FINAL": 4_202_733,
}

