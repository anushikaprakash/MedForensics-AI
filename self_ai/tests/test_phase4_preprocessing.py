"""Phase 4 preprocessing mathematics, leakage, reproducibility, and release tests."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from self_ai.src.data_generation.generator import build_records
from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.preprocessing.artifact_io import write_deterministic_npz,write_json
from self_ai.src.preprocessing.encoders import encode_hour,encode_weekday,validate_one_hot
from self_ai.src.preprocessing.feature_extractor import BINARY_FEATURES,COUNT_FEATURES,load_feature_contract,ordered_unscaled_vector,validate_raw_features
from self_ai.src.preprocessing.matrix_builder import build_unscaled
from self_ai.src.preprocessing.normalizer import TrainOnlyMinMax
from self_ai.src.preprocessing.transforms import log1p_nonnegative


ROOT=Path(__file__).resolve().parents[1]
SCHEMA,ORDER=load_feature_contract(ROOT/"config/feature_schema_v1.json")
LABELS={item["name"]:item["id"] for item in json.loads((ROOT/"config/label_map_v1.json").read_text(encoding="utf-8"))["labels"]}


@pytest.fixture(scope="module")
def fixture_records(): return build_records(444,400)[0]


def test_canonical_contract_count_order_and_uniqueness():
    assert len(ORDER)==SCHEMA["feature_count"]==40
    assert len(set(ORDER))==40
    assert ORDER[0]=="hour_sin" and ORDER[-1]=="same_source_system_events_10m"


def test_hour_cyclical_encoding_midnight_and_noon():
    assert encode_hour(0)==pytest.approx((0.0,1.0),abs=1e-12)
    assert encode_hour(12)==pytest.approx((0.0,-1.0),abs=1e-12)


def test_weekday_cycle_monday_zero_and_wrap():
    assert encode_weekday(0)==pytest.approx((0.0,1.0),abs=1e-12)
    assert encode_weekday(6)!=encode_weekday(0)
    with pytest.raises(ValueError): encode_weekday(7)


def test_one_hot_validation_and_invalid_multi_category():
    validate_one_hot([0,1,0],"fixture")
    with pytest.raises(ValueError): validate_one_hot([1,1,0],"fixture")
    with pytest.raises(ValueError): validate_one_hot([0,0,0],"fixture")


def test_unknown_category_and_severity_are_single_hot(fixture_records):
    other=next(r for r in fixture_records if r["features"]["category_other"]==1)
    validate_raw_features(other["features"],ORDER)
    assert sum(other["features"][n] for n in ORDER if n.startswith("category_"))==1


def test_binary_features_accept_only_zero_or_one(fixture_records):
    features=dict(fixture_records[0]["features"]);validate_raw_features(features,ORDER)
    features[BINARY_FEATURES[0]]=2
    with pytest.raises(ValueError,match="binary"):validate_raw_features(features,ORDER)


def test_log1p_transform_math_and_negative_rejection():
    assert log1p_nonnegative(0)==0
    assert log1p_nonnegative(4)==pytest.approx(math.log(5))
    with pytest.raises(ValueError):log1p_nonnegative(-1)


def test_normalizer_fits_train_only_and_transform_does_not_mutate_state():
    train=np.array([[0.,1.],[2.,5.]])
    scaler=TrainOnlyMinMax(["a","b"]).fit(train,"train");before=json.dumps(scaler.parameters,sort_keys=True)
    np.testing.assert_allclose(scaler.transform(train),[[0.,0.],[1.,1.]])
    np.testing.assert_allclose(scaler.transform(np.array([[4.,9.]])),[[2.,2.]])
    assert json.dumps(scaler.parameters,sort_keys=True)==before
    with pytest.raises(RuntimeError):scaler.fit(train,"train")
    with pytest.raises(ValueError):TrainOnlyMinMax(["a","b"]).fit(train,"test")


def test_constant_training_feature_maps_to_zero_without_refit():
    scaler=TrainOnlyMinMax(["constant"]).fit([[3.],[3.]],"train")
    assert scaler.transform([[3.],[9.]]).tolist()==[[0.],[0.]]
    assert scaler.parameters["constant"]["constant"] is True


def test_fixture_matrix_has_40_finite_features_and_valid_labels(fixture_records):
    X,y,ids,_=build_unscaled(fixture_records,ORDER,LABELS)
    assert X.shape==(400,40) and y.shape==(400,) and ids.shape==(400,)
    assert np.isfinite(X).all() and set(y.tolist())<=set(range(7)) and len(set(ids.tolist()))==400


def test_only_schema_features_enter_matrix(fixture_records):
    vector=ordered_unscaled_vector(fixture_records[0],ORDER)
    assert vector.shape==(40,)
    for forbidden in ("target","provenance","scenario_instance_id","annotation_basis","rule_id"):
        assert forbidden not in ORDER


def test_deterministic_npz_and_state_serialization(tmp_path):
    arrays={"X":np.array([[1.,2.]]),"y":np.array([1]),"sample_ids":np.array(["MFAI-EVT-1"])}
    first=write_deterministic_npz(tmp_path/"a.npz",arrays);second=write_deterministic_npz(tmp_path/"b.npz",arrays)
    assert first==second
    state={"z":1,"a":{"value":2}};write_json(tmp_path/"a.json",state);write_json(tmp_path/"b.json",state)
    assert sha256_file(tmp_path/"a.json")==sha256_file(tmp_path/"b.json")


def test_full_release_artifacts_match_manifest_and_source_integrity():
    processed=ROOT/"data/processed";manifest=json.loads((processed/"processed_manifest_v1.json").read_text(encoding="utf-8"));source=json.loads((ROOT/"data/dataset_manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_train_hash"]==source["train_file_hash"]
    assert manifest["source_validation_hash"]==source["validation_file_hash"]
    assert manifest["source_test_hash"]==source["test_file_hash"]
    for split in ("train","validation","test"):
        assert sha256_file(processed/f"{split}_matrix_v1.npz")==manifest[f"{split}_matrix_hash"]
    assert sha256_file(processed/"preprocessing_state_v1.json")==manifest["preprocessing_state_hash"]
    assert sha256_file(processed/"feature_order_v1.json")==manifest["feature_order_hash"]


def test_full_release_matrix_shapes_values_and_ids():
    expected={"train":9850,"validation":2090,"test":2060}
    for split,rows in expected.items():
        with np.load(ROOT/f"data/processed/{split}_matrix_v1.npz",allow_pickle=False) as data:
            assert data["X"].shape==(rows,40);assert data["y"].shape==(rows,);assert data["sample_ids"].shape==(rows,)
            assert np.isfinite(data["X"]).all();assert set(data["y"].tolist())<=set(range(7));assert len(set(data["sample_ids"].tolist()))==rows


def test_no_framework_weight_or_serialized_prediction_artifact_and_phase9_is_canonical():
    weights=[p for p in ROOT.rglob("*") if p.is_file() and p.suffix.lower() in {".pt",".pth",".ckpt",".h5",".keras"}]
    assert not weights
    assert (ROOT/"models/model_v1_candidate/weights.npz").is_file()
    assert (ROOT/"models/model_v1_candidate/training_manifest.json").is_file()
    assert (ROOT/"checkpoints/phase9/best_checkpoint.npz").is_file()
    assert (ROOT/"checkpoints/phase9/best_checkpoint_metadata.json").is_file()
    serialized_predictions = [
        p
        for p in ROOT.rglob("*prediction*")
        if p.is_file() and p.suffix.lower() not in {".py", ".pyc"}
    ]
    final_prediction = ROOT / "metrics/final_test_v1/final_test_predictions_v1.npz"
    access_log = ROOT / "release/test_access_log.json"
    final_completed = access_log.is_file() and json.loads(access_log.read_text(encoding="utf-8"))["evaluation_completed"]
    assert not serialized_predictions or (final_completed and serialized_predictions == [final_prediction])
