"""Static, non-configurable investigator-assistance safety metadata."""


def safety_metadata() -> dict:
    return {
        "investigator_assistance_only": True,
        "forensic_proof": False,
        "clinical_diagnosis": False,
        "legal_conclusion": False,
        "softmax_is_calibrated_probability": False,
        "warning": (
            "This local model output assists review. It is not forensic proof, a clinical "
            "diagnosis, a legal conclusion, or a calibrated probability of malicious truth."
        ),
    }
