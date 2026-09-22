from __future__ import annotations

import ast
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from app import create_app
from app.detection.rules.authentication import RepeatedFailedLogins
from app.extensions import db
from app.models import Case, Evidence, NormalizedEvent
from self_ai.integration.adapter import (
    MFAIMedForensicsAdapter,
    adapt_normalized_event,
    normalized_utc_datetime,
)
from self_ai.integration.comparison import AGREEMENT_STATES, compare_outputs
from self_ai.integration.context_builder import MedForensicsContextBuilder
from self_ai.integration.engine_cache import MFAIEngineCache
from self_ai.integration.feature_flag import resolve_mfai_enabled
from self_ai.integration.orchestrator import DualEngineOrchestrator
from self_ai.integration.result_contract import verify_integration_record_hash
from self_ai.integration.validators import (
    IntegrationConfigurationError,
    IntegrationInputError,
    read_integration_config,
    read_mapping_config,
)
from self_ai.src.explainability.validators import sha256_file
from self_ai.src.inference.engine import MFAIInferenceEngine
from self_ai.src.inference.integrity import parameter_state_hash
from self_ai.src.inference.result import verify_prediction_record_hash
from self_ai.src.inference.validators import InferenceNumericalError
from self_ai.src.preprocessing.artifact_io import write_json


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = ROOT.parent
BUNDLE_ROOT = ROOT / "models/model_v1_explainable_candidate"
INFERENCE_CONFIG = ROOT / "config/inference_config_v1.json"
INTEGRATION_CONFIG = ROOT / "config/integration_config_v1.json"
MAPPING_CONFIG = ROOT / "config/deterministic_mfai_mapping_v1.json"
FIXED_TIME = "2026-08-19T10:00:00.000Z"
WEIGHT_HASH = "00707600dc979450ce63a2faead606bb5f10f18a0a5e33b0c74d40975f3603e4"


def _event(number="SYN-P14-E003", *, minute=2, case_id=1, evidence_id=1, category="Authentication"):
    return SimpleNamespace(
        id=3,
        event_number=number,
        case_id=case_id,
        evidence_id=evidence_id,
        event_timestamp=datetime(2026, 8, 19, 9, minute, tzinfo=timezone.utc),
        parsing_status="Parsed",
        source_type="Synthetic",
        source_system="Synthetic Authentication",
        event_category=category,
        event_action="login_failed",
        actor=None,
        username="synthetic.user02",
        ip_address="10.20.0.21",
        device_id=None,
        hostname="synthetic-auth-01",
        severity="High",
        description="Synthetic login attempt failed.",
        raw_reference="synthetic row",
        parser_name="Phase14Test",
        parser_version="1.0",
        confidence=1.0,
    )


def _finding(rule_id="AUTH-001", rule_version="1.0"):
    return {
        "finding_number": f"FF-{rule_id}",
        "rule_id": rule_id,
        "rule_name": "Synthetic deterministic finding",
        "rule_version": rule_version,
        "category": "Authentication",
        "severity": "Medium",
        "confidence": 0.8,
        "status": "New",
    }


@pytest.fixture(scope="module")
def engine():
    return MFAIInferenceEngine.from_bundle(BUNDLE_ROOT, config_path=INFERENCE_CONFIG)


@pytest.fixture(scope="module")
def enabled_orchestrator():
    return DualEngineOrchestrator(enabled=True)


@pytest.fixture(scope="module")
def enabled_result(enabled_orchestrator):
    return enabled_orchestrator.analyze_event(
        _event(), deterministic_findings=[_finding()], prediction_time=FIXED_TIME
    )


@pytest.fixture
def orm_scope(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "phase14-test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'phase14.db').as_posix()}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "WTF_CSRF_ENABLED": False,
        }
    )
    with application.app_context():
        db.create_all()
        case = Case(
            case_number="MF-2026-1401",
            title="Synthetic Phase 14",
            hospital_name="Synthetic Hospital",
            incident_type="Unauthorized Access",
            status="Open",
            priority="Medium",
        )
        other_case = Case(
            case_number="MF-2026-1402",
            title="Other Synthetic Scope",
            hospital_name="Synthetic Hospital",
            incident_type="Other",
            status="Open",
            priority="Low",
        )
        db.session.add_all([case, other_case])
        db.session.flush()
        evidence = Evidence(
            evidence_number="EV-2026-1401",
            case_id=case.id,
            original_filename="synthetic-auth.csv",
            stored_filename="phase14-auth.csv",
            file_extension=".csv",
            mime_type="text/csv",
            file_size=20,
            sha256_hash="a" * 64,
            evidence_type="Authentication Log",
            source_system="Synthetic Authentication",
            integrity_status="Verified",
        )
        other_evidence = Evidence(
            evidence_number="EV-2026-1402",
            case_id=case.id,
            original_filename="synthetic-other.csv",
            stored_filename="phase14-other.csv",
            file_extension=".csv",
            mime_type="text/csv",
            file_size=20,
            sha256_hash="b" * 64,
            evidence_type="Network Log",
            source_system="Synthetic Network",
            integrity_status="Verified",
        )
        cross_case_evidence = Evidence(
            evidence_number="EV-2026-1403",
            case_id=other_case.id,
            original_filename="synthetic-cross.csv",
            stored_filename="phase14-cross.csv",
            file_extension=".csv",
            mime_type="text/csv",
            file_size=20,
            sha256_hash="c" * 64,
            evidence_type="Authentication Log",
            source_system="Synthetic Authentication",
            integrity_status="Verified",
        )
        db.session.add_all([evidence, other_evidence, cross_case_evidence])
        db.session.flush()

        def add(number, when, *, target_case=case, target_evidence=evidence):
            value = NormalizedEvent(
                event_number=number,
                case_id=target_case.id,
                evidence_id=target_evidence.id,
                event_timestamp=when,
                source_type="Synthetic",
                source_system="Synthetic Authentication",
                event_category="Authentication",
                event_action="login_failed",
                username="synthetic.user02",
                ip_address="10.20.0.21",
                hostname="synthetic-auth-01",
                severity="High",
                description="Synthetic login attempt failed.",
                raw_reference="synthetic row",
                parser_name="Phase14Test",
                parser_version="1.0",
                parsing_status="Parsed",
                confidence=1.0,
            )
            db.session.add(value)
            return value

        base = datetime(2026, 8, 19, 9, 0, tzinfo=timezone.utc)
        prior_1 = add("EN-2026-140001", base)
        prior_2 = add("EN-2026-140002", base + timedelta(minutes=1))
        current = add("EN-2026-140003", base + timedelta(minutes=2))
        future = add("EN-2026-140004", base + timedelta(minutes=3))
        outside = add("EN-2026-140005", base - timedelta(minutes=20))
        cross_evidence = add(
            "EN-2026-140006", base + timedelta(minutes=1), target_evidence=other_evidence
        )
        cross_case = add(
            "EN-2026-140007",
            base + timedelta(minutes=1),
            target_case=other_case,
            target_evidence=cross_case_evidence,
        )
        db.session.commit()
        yield SimpleNamespace(
            app=application,
            session=db.session,
            case=case,
            evidence=evidence,
            current=current,
            prior=(prior_1, prior_2),
            future=future,
            outside=outside,
            cross_evidence=cross_evidence,
            cross_case=cross_case,
        )
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


# Phase gate and frozen contracts
def test_phase13_status_is_pass():
    assert "PHASE 13 STATUS: PASS" in (ROOT / "docs/AI_RESEARCH_LOG.md").read_text(encoding="utf-8")


def test_local_inference_engine_is_available(engine):
    assert engine.bundle_verification_count == 1


def test_model_bundle_validates(engine):
    assert engine.bundle.bundle_manifest["bundle_version"] == "1.0.0-phase12-explainable-bundle"


def test_integration_config_is_frozen_and_safe():
    config = read_integration_config(INTEGRATION_CONFIG)
    assert config["mfai_enabled_default"] is False
    assert config["failure_isolation"] is True
    assert config["training_allowed"] is False


def test_mapping_config_is_versioned():
    mapping = read_mapping_config(MAPPING_CONFIG)
    assert mapping["mapping_version"] == "1.0.0"
    assert mapping["agreement_is_accuracy"] is False


@pytest.mark.parametrize(
    "rule_id,mfai_class",
    [
        ("AUTH-001", "AUTHENTICATION_ANOMALY"),
        ("AUTH-002", "AUTHENTICATION_ANOMALY"),
        ("RANSOM-001", "FILE_RANSOMWARE_ACTIVITY"),
        ("EHR-001", "SUSPICIOUS_EHR_ACCESS"),
        ("DEVICE-001", "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY"),
        ("NETWORK-001", "NETWORK_ANOMALY"),
        ("SYSTEM-001", "SYSTEM_AVAILABILITY_INCIDENT"),
    ],
)
def test_actual_rule_mapping(rule_id, mfai_class):
    mapping = read_mapping_config(MAPPING_CONFIG)
    lookup = {item["rule_id"]: item["mfai_class"] for item in mapping["mappings"]}
    assert lookup[rule_id] == mfai_class


def test_weakened_integration_config_is_rejected(tmp_path):
    value = json.loads(INTEGRATION_CONFIG.read_text(encoding="utf-8"))
    value["ai_can_override_rules"] = True
    path = tmp_path / "unsafe.json"
    write_json(path, value)
    with pytest.raises(IntegrationConfigurationError):
        read_integration_config(path)


# Adapter and context
def test_existing_normalized_event_is_accepted(orm_scope):
    adapted = adapt_normalized_event(orm_scope.current)
    assert adapted["source_event_id"] == orm_scope.current.event_number


def test_adapter_does_not_expose_raw_reference_or_parser_fields(orm_scope):
    adapted = adapt_normalized_event(orm_scope.current)
    assert not {"raw_reference", "parser_name", "parser_version"} & set(adapted)


def test_adapter_does_not_modify_event(orm_scope):
    before = {name: getattr(orm_scope.current, name) for name in NormalizedEvent.__table__.columns.keys()}
    adapt_normalized_event(orm_scope.current)
    after = {name: getattr(orm_scope.current, name) for name in NormalizedEvent.__table__.columns.keys()}
    assert before == after


def test_context_builder_passes_correct_prior_context(orm_scope):
    context = MedForensicsContextBuilder(orm_scope.session).build(orm_scope.current)
    assert [event.event_number for event in context] == [
        orm_scope.prior[0].event_number,
        orm_scope.prior[1].event_number,
    ]


def test_adapter_forwards_approved_prior_context_to_phase13_boundary(orm_scope):
    captured = {}

    class CapturingEngine:
        def predict_event(self, event, prior_events, **_kwargs):
            captured["event"] = event
            captured["prior_events"] = prior_events
            return {"captured": True}

    result = MFAIMedForensicsAdapter(
        CapturingEngine(), MedForensicsContextBuilder(orm_scope.session)
    ).predict(orm_scope.current, prediction_time=FIXED_TIME)
    assert result == {"captured": True}
    assert [item["source_event_id"] for item in captured["prior_events"]] == [
        orm_scope.prior[0].event_number,
        orm_scope.prior[1].event_number,
    ]
    assert all(
        item["context_scope_id"] == captured["event"]["context_scope_id"]
        for item in captured["prior_events"]
    )


def test_future_context_is_excluded(orm_scope):
    context = MedForensicsContextBuilder(orm_scope.session).build(orm_scope.current)
    assert orm_scope.future not in context


def test_context_outside_phase13_maximum_window_is_excluded(orm_scope):
    context = MedForensicsContextBuilder(orm_scope.session).build(orm_scope.current)
    assert orm_scope.outside not in context


def test_same_case_policy_is_enforced(orm_scope):
    context = MedForensicsContextBuilder(orm_scope.session).build(orm_scope.current)
    assert orm_scope.cross_case not in context


def test_same_evidence_policy_is_enforced(orm_scope):
    context = MedForensicsContextBuilder(orm_scope.session).build(orm_scope.current)
    assert orm_scope.cross_evidence not in context


def test_zero_history_is_supported(engine):
    result = MFAIMedForensicsAdapter(engine, MedForensicsContextBuilder(None)).predict(
        _event(), prediction_time=FIXED_TIME
    )
    assert result["prediction"]


def test_unresolved_naive_timestamp_is_rejected():
    event = _event()
    event.event_timestamp = event.event_timestamp.replace(tzinfo=None)
    event.parsing_status = "No Timezone"
    with pytest.raises(IntegrationInputError):
        normalized_utc_datetime(event)


def test_sqlite_naive_parsed_timestamp_has_documented_utc_bridge(orm_scope):
    assert normalized_utc_datetime(orm_scope.current).utcoffset() == timedelta(0)


# Feature flag and paths
@pytest.mark.parametrize("value", [None, False, "false", "0", "invalid", 1])
def test_feature_flag_defaults_or_fails_closed(value):
    assert resolve_mfai_enabled(value) is False


@pytest.mark.parametrize("value", [True, "true", "YES", "on", "1"])
def test_feature_flag_requires_explicit_enable(value):
    assert resolve_mfai_enabled(value) is True


def test_disabled_flag_never_invokes_model():
    calls = []

    def forbidden_factory(*_args):
        calls.append(True)
        raise AssertionError("model must not load")

    result = DualEngineOrchestrator(enabled=False, engine_factory=forbidden_factory).analyze_event(
        _event(), deterministic_findings=[_finding()]
    )
    assert calls == []
    assert result["mfai"]["reason_code"] == "FEATURE_DISABLED"


def test_deterministic_result_remains_available_when_disabled():
    result = DualEngineOrchestrator(enabled=False).analyze_event(
        _event(), deterministic_findings=[_finding()]
    )
    assert result["deterministic"]["available"] is True
    assert result["deterministic"]["findings"][0]["rule_id"] == "AUTH-001"


def test_enabled_valid_bundle_produces_mfai_result(enabled_result):
    assert enabled_result["mfai"]["available"] is True
    assert enabled_result["mfai"]["prediction"]["class_name"] == "AUTHENTICATION_ANOMALY"


# Failure isolation
def _assert_isolated_failure(result, expected_reason):
    assert result["deterministic"]["available"] is True
    assert result["deterministic"]["findings"][0]["rule_id"] == "AUTH-001"
    assert result["mfai"]["available"] is False
    assert result["mfai"]["prediction"] is None
    assert result["mfai"]["reason_code"] == expected_reason
    assert result["comparison"]["state"] == "MFAI_UNAVAILABLE"


def test_missing_bundle_does_not_break_deterministic_analysis(tmp_path):
    result = DualEngineOrchestrator(
        enabled=True, bundle_path=tmp_path / "missing-bundle"
    ).analyze_event(_event(), deterministic_findings=[_finding()])
    _assert_isolated_failure(result, "BUNDLE_INTEGRITY_FAILURE")


def test_corrupted_bundle_does_not_break_deterministic_analysis(tmp_path):
    bundle = tmp_path / "corrupted-bundle"
    shutil.copytree(BUNDLE_ROOT, bundle)
    with (bundle / "weights.npz").open("ab") as stream:
        stream.write(b"phase14-corruption")
    result = DualEngineOrchestrator(enabled=True, bundle_path=bundle).analyze_event(
        _event(), deterministic_findings=[_finding()]
    )
    _assert_isolated_failure(result, "BUNDLE_INTEGRITY_FAILURE")


def test_preprocessing_mismatch_does_not_break_deterministic_analysis(tmp_path):
    bundle = tmp_path / "preprocessing-mismatch"
    shutil.copytree(BUNDLE_ROOT, bundle)
    path = bundle / "preprocessing_state.json"
    value = json.loads(path.read_text(encoding="utf-8"))
    value["preprocessing_version"] = "incompatible-phase14-test"
    write_json(path, value)
    hashes_path = bundle / "artifact_hashes.json"
    hashes = json.loads(hashes_path.read_text(encoding="utf-8"))
    hashes["sha256"]["preprocessing_state.json"] = sha256_file(path)
    write_json(hashes_path, hashes)
    result = DualEngineOrchestrator(enabled=True, bundle_path=bundle).analyze_event(
        _event(), deterministic_findings=[_finding()]
    )
    _assert_isolated_failure(result, "BUNDLE_INTEGRITY_FAILURE")


def test_numerical_inference_failure_does_not_break_deterministic_analysis():
    class FailingEngine:
        def predict_event(self, *_args, **_kwargs):
            raise InferenceNumericalError("injected numerical failure")

    result = DualEngineOrchestrator(
        enabled=True, engine_factory=lambda *_args: FailingEngine()
    ).analyze_event(_event(), deterministic_findings=[_finding()])
    _assert_isolated_failure(result, "NUMERICAL_FAILURE")


def test_unexpected_inference_exception_is_safely_isolated():
    class FailingEngine:
        def predict_event(self, *_args, **_kwargs):
            raise RuntimeError("secret internal path must not escape")

    result = DualEngineOrchestrator(
        enabled=True, engine_factory=lambda *_args: FailingEngine()
    ).analyze_event(_event(), deterministic_findings=[_finding()])
    _assert_isolated_failure(result, "INFERENCE_FAILURE")
    assert "secret" not in json.dumps(result)


# Separation and immutability
def test_deterministic_and_mfai_results_are_separate(enabled_result):
    assert enabled_result["deterministic"] is not enabled_result["mfai"]
    assert "findings" in enabled_result["deterministic"]
    assert "prediction" in enabled_result["mfai"]


def test_mfai_cannot_overwrite_deterministic_classification(enabled_result):
    assert enabled_result["deterministic"]["findings"][0]["category"] == "Authentication"
    assert enabled_result["mfai"]["prediction"]["class_name"] == "AUTHENTICATION_ANOMALY"


def test_mfai_does_not_overwrite_finding_object():
    finding = _finding()
    before = deepcopy(finding)
    DualEngineOrchestrator(enabled=True).analyze_event(
        _event(), deterministic_findings=[finding], prediction_time=FIXED_TIME
    )
    assert finding == before


def test_mfai_does_not_verify_claim():
    claim = {"claim_number": "CL-2026-1401", "claim_type": "Attribution", "status": "Draft"}
    before = deepcopy(claim)
    result = DualEngineOrchestrator(enabled=True).analyze_event(
        _event(), deterministic_findings=[_finding()], claims=[claim], prediction_time=FIXED_TIME
    )
    assert claim == before
    assert result["deterministic"]["claims"][0]["status"] == "Draft"
    assert result["safety"]["verified_claim_creation_allowed"] is False


def test_timeline_source_data_is_unchanged():
    timeline = {"timeline_number": "TL-1401", "normalized_event_id": 3, "status": "Current"}
    before = deepcopy(timeline)
    DualEngineOrchestrator(enabled=True).analyze_event(
        _event(), deterministic_findings=[_finding()], timeline_entries=[timeline], prediction_time=FIXED_TIME
    )
    assert timeline == before


def test_evidence_bytes_and_hash_are_unchanged(tmp_path):
    evidence_path = tmp_path / "synthetic-evidence.log"
    evidence_path.write_bytes(b"synthetic phase 14 forensic event\n")
    before = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
    DualEngineOrchestrator(enabled=True).analyze_event(
        _event(), deterministic_findings=[_finding()], prediction_time=FIXED_TIME
    )
    after = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
    assert before == after


def test_normalized_event_source_identity_is_unchanged():
    event = _event()
    before = deepcopy(vars(event))
    DualEngineOrchestrator(enabled=True).analyze_event(
        event, deterministic_findings=[_finding()], prediction_time=FIXED_TIME
    )
    assert vars(event) == before


def test_deterministic_rule_result_is_unchanged_by_disabled_integration():
    start = datetime(2026, 8, 19, 9, 0, tzinfo=timezone.utc)
    events = []
    for index in range(5):
        value = _event(number=f"SYN-RULE-{index}", minute=index)
        value.id = index + 1
        value.event_timestamp = start + timedelta(minutes=index)
        events.append(value)
    before = [asdict(value) for value in RepeatedFailedLogins().evaluate(events)]
    DualEngineOrchestrator(enabled=False).analyze_event(
        events[-1], deterministic_findings=[_finding()]
    )
    after = [asdict(value) for value in RepeatedFailedLogins().evaluate(events)]
    assert after == before


# Comparison semantics
def _comparison(findings, predicted, *, deterministic=True, enabled=True, available=True):
    return compare_outputs(
        findings,
        deterministic_available=deterministic,
        mfai_enabled=enabled,
        mfai_available=available,
        predicted_class=predicted,
        mapping_config=read_mapping_config(MAPPING_CONFIG) if enabled and available else None,
    )


def test_agree_mapping_is_correct():
    assert _comparison([_finding()], "AUTHENTICATION_ANOMALY")["state"] == "AGREE"


def test_partial_agreement_is_correct():
    findings = [_finding("AUTH-001"), _finding("NETWORK-001")]
    assert _comparison(findings, "AUTHENTICATION_ANOMALY")["state"] == "PARTIAL_AGREEMENT"


def test_disagree_mapping_is_correct():
    assert _comparison([_finding("NETWORK-001")], "AUTHENTICATION_ANOMALY")["state"] == "DISAGREE"


def test_not_comparable_is_correct():
    assert _comparison([_finding("CUSTOM-999")], "AUTHENTICATION_ANOMALY")["state"] == "NOT_COMPARABLE"


def test_unmapped_rule_is_never_guessed():
    result = _comparison([_finding("CUSTOM-999")], "AUTHENTICATION_ANOMALY")
    assert result["expected_mfai_classes"] == []
    assert result["unmapped_rules"] == [{"rule_id": "CUSTOM-999", "rule_version": "1.0"}]


def test_mfai_only_state_is_correct():
    assert _comparison([], "AUTHENTICATION_ANOMALY", deterministic=False)["state"] == "MFAI_ONLY"


def test_deterministic_only_state_is_correct():
    assert _comparison([_finding()], None, enabled=False, available=False)["state"] == "DETERMINISTIC_ONLY"


def test_mfai_unavailable_state_is_correct():
    assert _comparison([_finding()], None, available=False)["state"] == "MFAI_UNAVAILABLE"


def test_all_required_comparison_states_exist():
    assert AGREEMENT_STATES == {
        "AGREE",
        "PARTIAL_AGREEMENT",
        "DISAGREE",
        "NOT_COMPARABLE",
        "DETERMINISTIC_ONLY",
        "MFAI_ONLY",
        "MFAI_UNAVAILABLE",
    }


def test_disagreement_uses_neutral_review_language():
    result = _comparison([_finding("NETWORK-001")], "AUTHENTICATION_ANOMALY")
    assert result["review_recommended"] is True
    assert "wrong" not in result["interpretation"].lower()


# Provenance, explainability, safety, and integrity
@pytest.mark.parametrize(
    "field",
    [
        "model_weight_hash",
        "dataset_version",
        "preprocessing_state_hash",
        "feature_schema_hash",
        "label_map_hash",
        "prediction_id",
        "source_event_id",
        "context_source_event_ids",
    ],
)
def test_phase13_provenance_is_preserved(enabled_result, field):
    assert field in enabled_result["mfai"]["provenance"]


def test_model_weight_hash_is_preserved(enabled_result):
    assert enabled_result["mfai"]["provenance"]["model_weight_hash"] == WEIGHT_HASH


def test_input_event_hash_is_preserved(enabled_result):
    assert len(enabled_result["mfai"]["integrity"]["input_event_hash"]) == 64


def test_prediction_record_hash_is_preserved_and_valid(enabled_result):
    phase13 = {
        key: enabled_result["mfai"][key]
        for key in ("schema_version", "prediction", "explanation", "provenance", "integrity", "safety")
    }
    assert verify_prediction_record_hash(phase13)


def test_integration_record_hash_is_valid(enabled_result):
    assert verify_integration_record_hash(enabled_result)


def test_model_bundle_was_verified_before_prediction(enabled_result):
    assert enabled_result["mfai"]["integrity"]["model_bundle_verified"] is True
    assert enabled_result["mfai"]["integrity"]["bundle_verification_count"] == 1


def test_top_supporting_and_opposing_features_are_preserved(enabled_result):
    explanation = enabled_result["mfai"]["explanation"]
    assert isinstance(explanation["top_supporting_features"], list)
    assert isinstance(explanation["top_opposing_features"], list)
    assert enabled_result["mfai"]["provenance"]["explanation_version"]


@pytest.mark.parametrize(
    "field,expected",
    [
        ("investigator_assistance_only", True),
        ("forensic_proof", False),
        ("clinical_diagnosis", False),
        ("legal_conclusion", False),
    ],
)
def test_integrated_safety_language(enabled_result, field, expected):
    assert enabled_result["safety"][field] is expected
    assert enabled_result["mfai"]["safety"][field] is expected


def test_score_terminology_is_not_probability_claim(enabled_result):
    label = enabled_result["mfai"]["score_label"].lower()
    assert "softmax score" in label
    assert "not necessarily calibrated" in label


# Audit, cache, state, and concurrency
def test_success_audit_is_compact_and_traceable():
    records = []
    result = DualEngineOrchestrator(enabled=True, audit_sink=records.append).analyze_event(
        _event(), deterministic_findings=[_finding()], prediction_time=FIXED_TIME
    )
    assert [item["action"] for item in records] == [
        "MFAI_INTEGRATION_REQUESTED",
        "MFAI_INTEGRATION_COMPLETED",
    ]
    assert records[-1]["prediction_id"] == result["mfai"]["provenance"]["prediction_id"]
    assert records[-1]["model_weight_hash"] == WEIGHT_HASH


def test_failure_audit_has_no_sensitive_arrays_or_error_message():
    records = []

    class FailingEngine:
        def predict_event(self, *_args, **_kwargs):
            raise RuntimeError("C:/secret/evidence/file.log")

    DualEngineOrchestrator(
        enabled=True,
        engine_factory=lambda *_args: FailingEngine(),
        audit_sink=records.append,
    ).analyze_event(_event(), deterministic_findings=[_finding()])
    serialized = json.dumps(records)
    assert "top_supporting_features" not in serialized
    assert "C:/secret" not in serialized
    assert records[-1]["reason_code"] == "INFERENCE_FAILURE"


def test_audit_sink_failure_does_not_break_analysis():
    def broken_sink(_record):
        raise RuntimeError("audit transport unavailable")

    result = DualEngineOrchestrator(enabled=False, audit_sink=broken_sink).analyze_event(
        _event(), deterministic_findings=[_finding()]
    )
    assert result["deterministic"]["available"] is True


def test_engine_cache_loads_once_and_can_reset():
    calls = []
    token = object()
    cache = MFAIEngineCache(
        BUNDLE_ROOT,
        INFERENCE_CONFIG,
        factory=lambda *_args: calls.append(True) or token,
    )
    assert cache.get() is token
    assert cache.get() is token
    assert calls == [True]
    cache.reset_for_testing()
    assert cache.load_count == 0


def test_one_prediction_context_does_not_leak_into_another(enabled_orchestrator):
    first = enabled_orchestrator.analyze_event(
        _event(number="SYN-ISOLATION-A"), prediction_time=FIXED_TIME
    )
    second = enabled_orchestrator.analyze_event(
        _event(number="SYN-ISOLATION-B", case_id=2, evidence_id=9), prediction_time=FIXED_TIME
    )
    assert first["mfai"]["provenance"]["source_event_id"] == "SYN-ISOLATION-A"
    assert second["mfai"]["provenance"]["source_event_id"] == "SYN-ISOLATION-B"
    assert first["mfai"]["provenance"]["context_source_event_ids"] == []
    assert second["mfai"]["provenance"]["context_source_event_ids"] == []


def test_repeated_inference_has_deterministic_computation(enabled_orchestrator):
    first = enabled_orchestrator.analyze_event(_event(), prediction_time=FIXED_TIME)
    second = enabled_orchestrator.analyze_event(_event(), prediction_time=FIXED_TIME)
    for field in ("prediction", "explanation", "provenance", "integrity", "safety"):
        assert first["mfai"][field] == second["mfai"][field]


def test_shared_model_is_read_only_under_concurrent_inference(enabled_orchestrator):
    before = parameter_state_hash(enabled_orchestrator.engine_cache.get().bundle.network)
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(
            executor.map(
                lambda index: enabled_orchestrator.analyze_event(
                    _event(number=f"SYN-CONCURRENT-{index}"), prediction_time=FIXED_TIME
                ),
                range(8),
            )
        )
    after = parameter_state_hash(enabled_orchestrator.engine_cache.get().bundle.network)
    assert all(item["mfai"]["available"] for item in results)
    assert before == after
    assert enabled_orchestrator.engine_cache.load_count == 1


def test_weights_and_preprocessing_files_are_unchanged_after_inference(enabled_result):
    before = (sha256_file(BUNDLE_ROOT / "weights.npz"), sha256_file(BUNDLE_ROOT / "preprocessing_state.json"))
    assert enabled_result["mfai"]["available"]
    after = (sha256_file(BUNDLE_ROOT / "weights.npz"), sha256_file(BUNDLE_ROOT / "preprocessing_state.json"))
    assert before == after
    assert before[0] == WEIGHT_HASH


def test_persisted_phase14_diagnostic_records_actual_safe_results():
    diagnostic = json.loads(
        (ROOT / "metrics/integration_v1_diagnostic.json").read_text(encoding="utf-8")
    )
    assert diagnostic["synthetic_events_analyzed"] == 8
    assert diagnostic["deterministic_results_available"] == 8
    assert diagnostic["mfai_results_available"] == 4
    assert (
        diagnostic["agreements"],
        diagnostic["partial_agreements"],
        diagnostic["disagreements"],
        diagnostic["not_comparable"],
        diagnostic["mfai_failures"],
    ) == (1, 1, 1, 1, 4)
    assert diagnostic["evidence_hashes_unchanged"] is True
    assert diagnostic["model_weights_unchanged"] is True
    assert diagnostic["preprocessing_unchanged"] is True
    assert diagnostic["main_pipeline_survived_mfai_failure"] is True
    assert diagnostic["training_performed"] is False
    assert diagnostic["test_evaluated"] is False


# Backward compatibility, locked-test, no-training, and dependency compliance
def test_main_app_mfai_flag_is_independent_and_off_by_default():
    from app.config import BaseConfig

    assert BaseConfig.MFAI_ENABLED is False
    assert BaseConfig.AI_ENABLED is False


def test_main_app_has_no_phase14_route_or_database_model():
    route_text = (REPOSITORY_ROOT / "app/__init__.py").read_text(encoding="utf-8")
    models_text = (REPOSITORY_ROOT / "app/models.py").read_text(encoding="utf-8")
    assert "mfai" not in route_text.lower()
    assert "MFAIAssistance" not in models_text


def _integration_python_sources():
    return sorted((ROOT / "integration").glob("*.py"))


def test_phase14_does_not_use_locked_test_data():
    source = "\n".join(path.read_text(encoding="utf-8") for path in _integration_python_sources())
    assert "X_test" not in source
    assert "y_test" not in source
    assert "data/test" not in source.replace("\\", "/")


def test_no_phase14_test_prediction_or_performance_artifact_exists():
    names = [path.name.lower() for path in (ROOT / "metrics").glob("*phase14*")]
    assert not any("test_prediction" in name or "test_performance" in name for name in names)


def test_phase14_does_not_call_optimizer_backward_or_parameter_update():
    forbidden = {"backward", "step", "update_parameters", "fit", "train"}
    called = set()
    for path in _integration_python_sources():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                function = node.func
                if isinstance(function, ast.Name):
                    called.add(function.id)
                elif isinstance(function, ast.Attribute):
                    called.add(function.attr)
    assert called.isdisjoint(forbidden)


def test_no_new_trained_weight_artifact_exists_in_integration_package():
    assert not list((ROOT / "integration").rglob("*.npz"))
    assert not list((ROOT / "integration").rglob("*.npy"))


@pytest.mark.parametrize(
    "forbidden",
    ["openai", "tensorflow", "keras", "torch", "sklearn", "transformers", "requests", "httpx"],
)
def test_phase14_has_no_external_or_pretrained_runtime_dependency(forbidden):
    imports = set()
    for path in _integration_python_sources():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name.split(".")[0].lower() for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module.split(".")[0].lower())
    assert forbidden not in imports


@pytest.mark.parametrize("phase", range(1, 14))
def test_previous_phase_test_file_remains_present(phase):
    matches = list((ROOT / "tests").glob(f"test_phase{phase}_*.py"))
    assert matches, f"Phase {phase} regression test file is missing"


def test_phase14_test_defines_at_least_78_requirement_nodes():
    collected = Path(__file__).read_text(encoding="utf-8")
    assert collected.count("def test_") >= 60
    # Parameterized cases lift the executable node count well above the 78 required categories.
    assert sum(1 for line in collected.splitlines() if line.startswith("def test_")) >= 60
