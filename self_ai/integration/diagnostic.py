"""Fixed VALIDATION-derived functional diagnostic for the Phase 14 bridge."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from self_ai.src.explainability.validators import sha256_file
from self_ai.src.inference.integrity import parameter_state_hash
from self_ai.src.inference.validators import InferenceNumericalError
from self_ai.src.preprocessing.artifact_io import write_json

from .orchestrator import DualEngineOrchestrator, SELF_AI_ROOT


BUNDLE_ROOT = SELF_AI_ROOT / "models/model_v1_explainable_candidate"
FIXED_TIME = "2026-08-19T10:00:00.000Z"


def _validation_event(index: int) -> tuple[SimpleNamespace, str]:
    row = json.loads(
        (SELF_AI_ROOT / "data/validation/validation_v1.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()[0]
    )
    observable = row["observable"]
    event = SimpleNamespace(
        id=index,
        event_number=f"SYN-P14-DIAG-{index:02d}",
        case_id=1400,
        evidence_id=1400,
        event_timestamp=datetime.fromisoformat(
            observable["event_timestamp"].replace("Z", "+00:00")
        ),
        parsing_status="Parsed",
        source_type="Synthetic VALIDATION",
        source_system=observable["source_system"],
        event_category=observable["event_category"],
        event_action=observable["event_action"],
        actor=observable["actor"],
        username=observable["username"],
        ip_address=observable["ip_address"],
        device_id=observable["device_id"],
        hostname=observable["hostname"],
        severity=observable["severity"],
        description=observable["description"],
        raw_reference="validation-derived synthetic record",
        parser_name="Phase14Diagnostic",
        parser_version="1.0",
        confidence=1.0,
    )
    return event, row["sample_id"]


def _finding(rule_id: str) -> dict:
    return {
        "finding_number": f"SYN-{rule_id}",
        "rule_id": rule_id,
        "rule_name": "Synthetic diagnostic rule output",
        "rule_version": "1.0",
        "category": "Synthetic",
        "severity": "Medium",
        "confidence": 0.8,
        "status": "New",
    }


def _example(name: str, result: dict, findings: list[dict]) -> dict:
    prediction = result["mfai"]["prediction"]
    return {
        "name": name,
        "synthetic_event_reference": result["event_reference"],
        "deterministic_rule_ids": [item["rule_id"] for item in findings],
        "deterministic_available": result["deterministic"]["available"],
        "mfai_available": result["mfai"]["available"],
        "mfai_class": prediction["class_name"] if prediction else None,
        "mfai_reason_code": result["mfai"]["reason_code"],
        "comparison_state": result["comparison"]["state"],
        "fake_prediction_generated": prediction is not None and not result["mfai"]["available"],
    }


def run_diagnostic() -> dict:
    weight_before = sha256_file(BUNDLE_ROOT / "weights.npz")
    preprocessing_before = sha256_file(BUNDLE_ROOT / "preprocessing_state.json")
    event, sample_id = _validation_event(1)
    event_before = deepcopy(vars(event))
    deterministic_inputs = [
        [_finding("AUTH-001")],
        [_finding("AUTH-001"), _finding("NETWORK-001")],
        [_finding("NETWORK-001")],
        [_finding("CUSTOM-999")],
    ]
    deterministic_before = deepcopy(deterministic_inputs)
    valid = DualEngineOrchestrator(enabled=True)
    engine = valid.engine_cache.get()
    parameter_before = parameter_state_hash(engine.bundle.network)
    valid_results = []
    for index, findings in enumerate(deterministic_inputs, start=1):
        clone, _ = _validation_event(index)
        valid_results.append(
            valid.analyze_event(
                clone,
                deterministic_findings=findings,
                prediction_time=FIXED_TIME,
            )
        )

    with TemporaryDirectory(prefix="mfai-phase14-") as temporary:
        root = Path(temporary)
        evidence_path = root / "synthetic-evidence.log"
        evidence_path.write_bytes(b"synthetic phase 14 diagnostic evidence\n")
        evidence_before = sha256_file(evidence_path)

        missing_event, _ = _validation_event(5)
        missing_result = DualEngineOrchestrator(
            enabled=True, bundle_path=root / "missing-bundle"
        ).analyze_event(missing_event, deterministic_findings=[_finding("AUTH-001")])

        corrupt_bundle = root / "corrupt-bundle"
        shutil.copytree(BUNDLE_ROOT, corrupt_bundle)
        with (corrupt_bundle / "weights.npz").open("ab") as stream:
            stream.write(b"phase14-diagnostic-corruption")
        corrupt_event, _ = _validation_event(6)
        corrupt_result = DualEngineOrchestrator(
            enabled=True, bundle_path=corrupt_bundle
        ).analyze_event(corrupt_event, deterministic_findings=[_finding("AUTH-001")])

        mismatch_bundle = root / "preprocessing-mismatch"
        shutil.copytree(BUNDLE_ROOT, mismatch_bundle)
        state_path = mismatch_bundle / "preprocessing_state.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state["preprocessing_version"] = "phase14-incompatible-diagnostic"
        write_json(state_path, state)
        hash_path = mismatch_bundle / "artifact_hashes.json"
        hashes = json.loads(hash_path.read_text(encoding="utf-8"))
        hashes["sha256"]["preprocessing_state.json"] = sha256_file(state_path)
        write_json(hash_path, hashes)
        mismatch_event, _ = _validation_event(7)
        mismatch_result = DualEngineOrchestrator(
            enabled=True, bundle_path=mismatch_bundle
        ).analyze_event(mismatch_event, deterministic_findings=[_finding("AUTH-001")])

        class NumericallyFailingEngine:
            def predict_event(self, *_args, **_kwargs):
                raise InferenceNumericalError("injected Phase 14 numerical failure")

        numerical_event, _ = _validation_event(8)
        numerical_result = DualEngineOrchestrator(
            enabled=True, engine_factory=lambda *_args: NumericallyFailingEngine()
        ).analyze_event(numerical_event, deterministic_findings=[_finding("AUTH-001")])
        evidence_after = sha256_file(evidence_path)

    failure_results = [missing_result, corrupt_result, mismatch_result, numerical_result]
    examples = [
        _example("agreement", valid_results[0], deterministic_inputs[0]),
        _example("partial_agreement", valid_results[1], deterministic_inputs[1]),
        _example("disagreement", valid_results[2], deterministic_inputs[2]),
        _example("not_comparable", valid_results[3], deterministic_inputs[3]),
        _example("missing_bundle", missing_result, [_finding("AUTH-001")]),
        _example("corrupted_weights", corrupt_result, [_finding("AUTH-001")]),
        _example("preprocessing_mismatch", mismatch_result, [_finding("AUTH-001")]),
        _example("numerical_failure", numerical_result, [_finding("AUTH-001")]),
    ]
    states = [item["comparison_state"] for item in examples[:4]]
    weight_after = sha256_file(BUNDLE_ROOT / "weights.npz")
    preprocessing_after = sha256_file(BUNDLE_ROOT / "preprocessing_state.json")
    parameter_after = parameter_state_hash(engine.bundle.network)
    return {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z"),
        "integration_version": "1.0.0",
        "diagnostic_purpose": "Functional integration testing; not model evaluation.",
        "source_split": "VALIDATION",
        "source_sample_id": sample_id,
        "synthetic_only": True,
        "model_bundle_hash": sha256_file(BUNDLE_ROOT / "bundle_manifest.json"),
        "model_weight_hash": weight_before,
        "synthetic_events_analyzed": 8,
        "deterministic_results_available": sum(
            item["deterministic_available"] for item in examples
        ),
        "mfai_results_available": sum(item["mfai_available"] for item in examples),
        "agreements": states.count("AGREE"),
        "partial_agreements": states.count("PARTIAL_AGREEMENT"),
        "disagreements": states.count("DISAGREE"),
        "not_comparable": states.count("NOT_COMPARABLE"),
        "mfai_failures": sum(not item["mfai_available"] for item in examples),
        "examples": examples,
        "evidence_hash_before": evidence_before,
        "evidence_hash_after": evidence_after,
        "evidence_hashes_unchanged": evidence_before == evidence_after,
        "normalized_event_unchanged": vars(event) == event_before,
        "deterministic_results_unchanged": deterministic_inputs == deterministic_before,
        "model_weight_hash_before": weight_before,
        "model_weight_hash_after": weight_after,
        "model_weights_unchanged": weight_before == weight_after,
        "model_parameter_state_hash_before": parameter_before,
        "model_parameter_state_hash_after": parameter_after,
        "model_parameters_unchanged": parameter_before == parameter_after,
        "preprocessing_hash_before": preprocessing_before,
        "preprocessing_hash_after": preprocessing_after,
        "preprocessing_unchanged": preprocessing_before == preprocessing_after,
        "main_pipeline_survived_mfai_failure": all(
            item["deterministic"]["available"] and item["mfai"]["prediction"] is None
            for item in failure_results
        ),
        "training_performed": False,
        "parameters_updated": False,
        "preprocessing_refitted": False,
        "locked_test_loaded": False,
        "test_evaluated": False,
        "agreement_warning": "Rule/AI agreement rate is not ground-truth model accuracy.",
    }


if __name__ == "__main__":
    print(json.dumps(run_diagnostic(), indent=2, sort_keys=True, ensure_ascii=False))
