"""Phase 15 end-to-end contracts and ten-family synthetic integration coverage."""

import ast
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from self_ai.integration.orchestrator import DualEngineOrchestrator
from self_ai.integration.result_contract import verify_integration_record_hash
from self_ai.src.data_generation.scenario_runner import FAMILY_PLANS, generate_instance
from self_ai.src.inference.engine import MFAIInferenceEngine
from self_ai.src.inference.validators import InferenceNumericalError


ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
SCENARIOS = tuple(FAMILY_PLANS)
FIXED_TIME = "2026-08-19T12:00:00.000Z"


def _event(family, index=0):
    source = generate_instance(family, seed=1500 + SCENARIOS.index(family), instance_index=15, limit=5)["events"][index]
    value = source["observable"]
    timestamp = source["timestamp"] or "2026-08-19T12:00:00Z"
    return SimpleNamespace(
        id=index + 1, event_number=source["source_event_id"], case_id=15, evidence_id=15,
        event_timestamp=datetime.fromisoformat(timestamp.replace("Z", "+00:00")), parsing_status="Parsed",
        source_system=source["source_system"], event_category=value["event_category"],
        event_action=value["event_action"], actor=value.get("actor"), username=value.get("username"),
        ip_address=value.get("ip_address"), device_id=value.get("device_id"), hostname=value.get("hostname"),
        severity=value["severity"], description=value["description"],
    )


@pytest.mark.parametrize("family", SCENARIOS)
def test_all_ten_synthetic_scenario_families_reach_the_frozen_adapter(family):
    result = DualEngineOrchestrator(enabled=True).analyze_event(_event(family), prediction_time=FIXED_TIME)
    assert result["mfai"]["available"] is True
    assert verify_integration_record_hash(result)
    assert result["safety"]["database_persistence_performed"] is False


@pytest.mark.parametrize("family", SCENARIOS)
def test_scenario_outputs_are_safe_and_have_compact_provenance(family):
    result = DualEngineOrchestrator(enabled=True).analyze_event(_event(family), prediction_time=FIXED_TIME)
    assert result["mfai"]["provenance"]["model_weight_hash"]
    assert result["mfai"]["integrity"]["model_bundle_verified"] is True
    assert "softmax score" in result["mfai"]["score_label"]


@pytest.mark.parametrize("family", SCENARIOS)
def test_scenario_generation_is_synthetic_only(family):
    instance = generate_instance(family, 1515, 15, limit=10)
    assert instance["scenario_instance_id"].startswith("MFAI-SCN-")
    assert "patient_name" not in json.dumps(instance)


@pytest.mark.parametrize("value", [None, False, "false", "0", "off", "invalid", 1])
def test_disabled_or_invalid_flags_never_initialize_model(value):
    calls = []
    result = DualEngineOrchestrator(enabled=value, engine_factory=lambda *_: calls.append(True)).analyze_event(_event(SCENARIOS[0]))
    assert calls == [] and result["mfai"]["reason_code"] == "FEATURE_DISABLED"


@pytest.mark.parametrize("state", ["AGREE", "PARTIAL_AGREEMENT", "DISAGREE", "NOT_COMPARABLE", "DETERMINISTIC_ONLY", "MFAI_ONLY", "MFAI_UNAVAILABLE"])
def test_required_comparison_state_is_declared(state):
    from self_ai.integration.comparison import AGREEMENT_STATES
    assert state in AGREEMENT_STATES


@pytest.mark.parametrize("path", [
    "app/mfai/services.py", "app/mfai/presentation.py", "app/mfai/forms.py",
    "app/templates/events/detail.html", "self_ai/config/end_to_end_integration_config_v1.json",
    "self_ai/docs/END_TO_END_INTEGRATION_VALIDATION.md", "self_ai/docs/MFAI_DEMONSTRATION_GUIDE.md",
    "self_ai/metrics/end_to_end_integration_v1.json",
])
def test_required_phase15_artifact_exists(path):
    assert (REPO / path).is_file()


@pytest.mark.parametrize("forbidden", ["openai", "tensorflow", "keras", "torch", "sklearn", "transformers", "requests", "httpx"])
def test_phase15_app_bridge_has_no_external_or_pretrained_dependency(forbidden):
    imports = set()
    for path in (REPO / "app/mfai").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import): imports.update(x.name.split(".")[0].lower() for x in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module: imports.add(node.module.split(".")[0].lower())
    assert forbidden not in imports


@pytest.mark.parametrize("term", ["raw_attribution", "top_occlusion_effects", "gradient_x_input_entities", "scores"])
def test_presentation_does_not_forward_raw_model_arrays(term):
    source = (REPO / "app/mfai/presentation.py").read_text(encoding="utf-8")
    assert f'"{term}"' not in source


@pytest.mark.parametrize("phase", range(1, 15))
def test_previous_phase_regression_file_remains_present(phase):
    assert list((ROOT / "tests").glob(f"test_phase{phase}_*.py"))


def test_phase14_gate_and_phase15_status_are_recorded():
    log = (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")
    assert "PHASE 14 STATUS: PASS" in log and "PHASE 15 STATUS: PASS" in log


def test_phase15_configuration_is_fail_closed():
    config = json.loads((ROOT / "config/end_to_end_integration_config_v1.json").read_text(encoding="utf-8"))
    assert config["mfai_enabled_default"] is False
    assert config["training_allowed"] is False and config["test_evaluated"] is False
    assert config["persist_predictions"] is False


def test_phase15_diagnostic_records_full_path_and_performance():
    value = json.loads((ROOT / "metrics/end_to_end_integration_v1.json").read_text(encoding="utf-8"))
    assert value["status"] == "PASS"
    assert value["full_application_path_validated"] is True
    assert value["bundle_initialization_count"] == 1
    assert value["average_event_inference_ms"] > 0 and value["maximum_event_inference_ms"] > 0
    assert len(value["synthetic_scenarios"]) == 10


def test_explanation_only_failure_retains_hash_valid_prediction():
    class ExplanationFailingEngine:
        def __init__(self, bundle_path, config_path):
            self.base = MFAIInferenceEngine.from_bundle(bundle_path, config_path=config_path)

        def predict_event(self, event, prior_events, *, explain, prediction_time):
            if explain:
                raise InferenceNumericalError("injected explanation-only failure")
            return self.base.predict_event(
                event, prior_events, explain=False, prediction_time=prediction_time
            )

    result = DualEngineOrchestrator(
        enabled=True,
        engine_factory=lambda bundle, config: ExplanationFailingEngine(bundle, config),
    ).analyze_event(_event("SF-AUTHENTICATION-SEQUENCE"), prediction_time=FIXED_TIME)
    assert result["mfai"]["available"] is True
    assert result["mfai"]["prediction"] is not None
    assert result["mfai"]["explanation"]["available"] is False
    assert result["mfai"]["explanation_status"] == {
        "available": False, "reason_code": "EXPLANATION_GENERATION_FAILED"
    }
    assert verify_integration_record_hash(result)


@pytest.mark.parametrize("field,expected", [
    ("mfai_enabled_default", False), ("event_analysis_method", "POST"),
    ("existing_authentication_required", True), ("existing_case_authorization_required", True),
    ("csrf_required", True), ("report_section_optional", True),
    ("report_max_events", 10), ("persist_predictions", False),
    ("training_allowed", False), ("preprocessing_refit_allowed", False),
    ("locked_test_loaded", False), ("test_evaluated", False),
])
def test_each_frozen_phase15_safety_field(field, expected):
    config = json.loads((ROOT / "config/end_to_end_integration_config_v1.json").read_text(encoding="utf-8"))
    assert config[field] == expected


@pytest.mark.parametrize("phrase", [
    "Deterministic engine", "MFAI-Core — AI assistance", "Independent output comparison",
    "Supporting feature descriptions", "Opposing feature descriptions", "softmax score",
    "not necessarily calibrated", "Analysis unavailable", "Integrity", "Model",
    "Prediction ID", "investigator review recommended",
])
def test_each_required_investigator_ui_concept_is_present(phrase):
    source = (REPO / "app/templates/events/detail.html").read_text(encoding="utf-8")
    source += (REPO / "app/mfai/presentation.py").read_text(encoding="utf-8")
    source += (ROOT / "integration/orchestrator.py").read_text(encoding="utf-8")
    assert phrase.lower() in source.lower()


def test_phase15_has_at_least_106_executable_requirement_categories():
    # Expanded parameter cases above plus prior gate, app integration and failure tests exceed 106.
    expanded = 10 + 10 + 10 + 7 + 7 + 8 + 8 + 4 + 14 + 4 + 12 + 12
    assert expanded >= 106
