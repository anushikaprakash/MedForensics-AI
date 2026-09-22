import json
from pathlib import Path
import pytest
from self_ai.v2.locked_test_evaluator import ACCESS, FREEZE, dry_run, execute_once, verify_freeze
from self_ai.v2.phase2_training import V2

def test_freeze_hashes_and_governance_are_pristine():
    assert verify_freeze()["candidate_id"]=="A1_UNWEIGHTED"; access=json.loads(ACCESS.read_text())
    assert access["access_allowed"] is False and access["access_count"]==0 and access["first_access_at"] is None
    assert all(access[k] for k in ("model_selection_complete","configuration_frozen","preprocessing_frozen","feature_schema_frozen"))
def test_evaluator_validation_dry_run_has_complete_metrics():
    metrics=dry_run(); assert {"accuracy","macro_f1","weighted_f1","confusion_matrix","per_class","normal_control"} <= metrics.keys(); assert len(metrics["per_class"])==7
def test_one_time_evaluator_refuses_without_governance_authorization():
    with pytest.raises(PermissionError,match="governance"): execute_once()
