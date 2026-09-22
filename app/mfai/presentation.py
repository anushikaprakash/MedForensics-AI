"""Safe investigator-facing views of Phase 14 integration results."""

from __future__ import annotations

from self_ai.integration.result_contract import verify_integration_record_hash


DISCLAIMER = (
    "MFAI-Core output assists investigator review only. It is not forensic proof, "
    "a clinical diagnosis, a legal conclusion, or a calibrated probability of malicious truth."
)


def _reasons(items) -> list[str]:
    """Return descriptions only; attribution indices, values and gradients stay internal."""

    result = []
    for item in items or ():
        description = item.get("description") if isinstance(item, dict) else None
        if description:
            result.append(str(description)[:300])
    return result[:5]


def present(result: dict, *, include_scores: bool = False) -> dict:
    deterministic = result.get("deterministic") or {}
    mfai = result.get("mfai") or {}
    comparison = result.get("comparison") or {}
    prediction = mfai.get("prediction") or {}
    explanation = mfai.get("explanation") or {}
    provenance = mfai.get("provenance") or {}
    integrity = mfai.get("integrity") or {}
    integrity_verified = bool(
        mfai.get("available")
        and integrity.get("model_bundle_verified") is True
        and verify_integration_record_hash(result)
    )
    view = {
        "event_reference": result.get("event_reference"),
        "deterministic": {
            "available": bool(deterministic.get("available")),
            "findings": [
                {
                    "reference": item.get("finding_reference"),
                    "rule_id": item.get("rule_id"),
                    "rule_name": item.get("rule_name"),
                    "severity": item.get("severity"),
                    "status": item.get("status"),
                }
                for item in deterministic.get("findings") or ()
            ],
        },
        "mfai": {
            "enabled": bool(mfai.get("enabled")),
            "available": bool(mfai.get("available")),
            "reason_code": mfai.get("reason_code"),
            "class_name": prediction.get("class_name"),
            "softmax_score": prediction.get("top_softmax_score"),
            "score_label": mfai.get("score_label"),
            "supporting_reasons": _reasons(explanation.get("top_supporting_features")),
            "opposing_reasons": _reasons(explanation.get("top_opposing_features")),
            "explanation_available": bool(explanation.get("available")),
            "explanation_reason_code": (mfai.get("explanation_status") or {}).get("reason_code"),
            "model_version": provenance.get("model_version"),
            "model_weight_hash": provenance.get("model_weight_hash"),
            "prediction_id": provenance.get("prediction_id"),
            "integrity_status": "VERIFIED" if integrity_verified else "NOT VERIFIED",
        },
        "comparison": {
            "state": comparison.get("state"),
            "review_recommended": bool(comparison.get("review_recommended")),
            "interpretation": comparison.get("interpretation"),
        },
        "disclaimer": DISCLAIMER,
    }
    if include_scores and integrity_verified:
        view['mfai']['class_scores'] = dict(prediction.get('scores') or {})
        view['mfai']['prediction_timestamp'] = provenance.get('prediction_timestamp')
    return view
