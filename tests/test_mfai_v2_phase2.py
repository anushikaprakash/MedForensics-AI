import hashlib
from pathlib import Path
import numpy as np
import pytest
from self_ai.v2.phase2_training import Candidate, LABELS, V2, _forward, _initialise, class_weights_from_train, load_candidate, load_split, normal_control, parameter_count, select_candidate, weighted_cross_entropy

ROOT = V2.parent

def test_only_train_validation_and_contract():
    X, y, order = load_split("train")
    assert X.shape == (6282, 40) and y.shape == (6282,) and len(order) == 40 and X.dtype == np.float64 and np.isfinite(X).all()
    Xv, yv, _ = load_split("validation"); assert Xv.shape == (2307, 40) and yv.shape == (2307,)

@pytest.mark.parametrize("name", ["locked_test", "robustness", "test", "../locked_test"])
def test_locked_test_inaccessible(name):
    with pytest.raises(PermissionError): load_split(name)

def test_deterministic_he_and_seven_output():
    a = _initialise((40, 24, 12, 7), 260901); b = _initialise((40, 24, 12, 7), 260901)
    assert all(np.array_equal(x, y) for p, q in zip(a, b) for x, y in zip(p, q))
    assert _forward(np.zeros((3, 40)), a)[0].shape == (3, 7)

def test_weighted_loss_math_and_train_only_weights():
    y = np.array([0, 0, 1]); w = class_weights_from_train(np.array([0,0,1,2,3,4,5,6]))
    p = np.array([[.8,.2],[.5,.5],[.1,.9]])
    expected = np.sum(-np.log(p[np.arange(3),y])*np.array([2.,2.,3.]))/7
    assert weighted_cross_entropy(p,y,np.array([2.,3.])) == pytest.approx(expected)
    assert w.shape == (7,) and np.isfinite(w).all()

def test_selection_is_macro_f1_first_then_minority_and_simplicity():
    def r(cid, macro, minority, hidden=(24,12)):
        return {"candidate":Candidate(cid,hidden,True,1),"metrics":{"macro_f1":macro,"minority_mean_recall":minority,"weighted_f1":.8,"validation_loss":.2,"per_class":[{"recall":1}]*7}}
    assert select_candidate([r("low",.7,.9),r("high",.8,.1)])["candidate"].candidate_id == "high"
    assert parameter_count((24,12)) == 1375

def test_saved_candidate_reload_and_metrics():
    phase = V2/"models/phase2"; manifest = __import__('json').loads((phase/"phase2_manifest.json").read_text())
    selected = phase/"candidates"/manifest["selected_candidate"]
    params = load_candidate(selected); config=__import__('json').loads((selected/"architecture.json").read_text()); metrics=__import__('json').loads((selected/"validation_metrics.json").read_text())
    assert len(params)==len(config["architecture"])-1 and len(metrics["per_class"])==7 and metrics["normal_control"]["normal_support"]==1945

def test_selected_config_frozen_locked_access_zero_and_v1_unchanged():
    phase=V2/"models/phase2"; frozen=__import__('json').loads((phase/"selected_configuration.json").read_text()); access=__import__('json').loads((V2/"config/locked_test_access.json").read_text()); manifest=__import__('json').loads((phase/"phase2_manifest.json").read_text())
    assert frozen["status"].startswith("FROZEN") and frozen["locked_test_evaluated"] is False and access["access_count"]==0
    assert hashlib.sha256((ROOT/"release/final_freeze_manifest.json").read_bytes()).hexdigest()==manifest["v1_freeze_manifest_sha256"]
