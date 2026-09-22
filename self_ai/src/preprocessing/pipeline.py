"""Deterministic full Dataset v1 preprocessing CLI."""

from collections import Counter
import json
from pathlib import Path

import numpy as np

from self_ai.src.data_generation.hashing import record_hash,sha256_file
from self_ai.src.data_generation.shortcut_audit import audit_shortcuts
from . import FEATURE_ORDER_VERSION,PREPROCESSING_VERSION
from .artifact_io import write_deterministic_npz,write_json
from .feature_extractor import BINARY_FEATURES,CATEGORY_FEATURES,COUNT_FEATURES,SEVERITY_FEATURES,load_feature_contract
from .matrix_builder import build_unscaled
from .normalizer import TrainOnlyMinMax
from .validators import validate_matrix


def project_root(): return Path(__file__).resolve().parents[2]
def load_jsonl(path):
    with Path(path).open(encoding="utf-8") as handle:return [json.loads(line) for line in handle if line.strip()]
def stats(X,feature_order):
    return {name:{"minimum":float(X[:,i].min()),"maximum":float(X[:,i].max()),"mean":float(X[:,i].mean()),"standard_deviation":float(X[:,i].std()),"zero_count":int((X[:,i]==0).sum()),"nonzero_count":int((X[:,i]!=0).sum()),"constant":bool(np.all(X[:,i]==X[0,i]))} for i,name in enumerate(feature_order)}


def verify_source_integrity(root,manifest):
    files={"train":root/"data/train/train_v1.jsonl","validation":root/"data/validation/validation_v1.jsonl","test":root/"data/test/test_v1.jsonl"}
    expected={"train":manifest["train_file_hash"],"validation":manifest["validation_file_hash"],"test":manifest["test_file_hash"]}
    actual={name:sha256_file(path) for name,path in files.items()}
    if actual!=expected: raise ValueError(f"Dataset v1 source hash mismatch: {actual}")
    return files,actual


def build(output_dir=None):
    root=project_root();manifest=json.loads((root/"data/dataset_manifest.json").read_text(encoding="utf-8"));files,source_hashes=verify_source_integrity(root,manifest)
    feature_schema,feature_order=load_feature_contract(root/"config/feature_schema_v1.json")
    label_schema=json.loads((root/"config/label_map_v1.json").read_text(encoding="utf-8"));label_map={item["name"]:item["id"] for item in label_schema["labels"]};label_ids=set(label_map.values())
    records={name:load_jsonl(path) for name,path in files.items()}
    expected={"train":manifest["train_samples"],"validation":manifest["validation_samples"],"test":manifest["test_samples"]}
    built={name:build_unscaled(rows,feature_order,label_map) for name,rows in records.items()}
    count_indices=[feature_order.index(name) for name in COUNT_FEATURES]
    normalizer=TrainOnlyMinMax(COUNT_FEATURES).fit(built["train"][0][:,count_indices],partition="train")
    prefit_counts={name:built[name][0][:,count_indices].copy() for name in built}
    for name,(X,y,sample_ids,scenario_ids) in built.items(): X[:,count_indices]=normalizer.transform(X[:,count_indices])
    out_of_range={name:normalizer.out_of_range(prefit_counts[name]) for name in ("validation","test")}
    validations={name:validate_matrix(X,y,sample_ids,expected[name],len(feature_order),label_ids) for name,(X,y,sample_ids,_) in built.items()}
    output=Path(output_dir) if output_dir else root/"data/processed";output.mkdir(parents=True,exist_ok=True)
    feature_order_doc={"feature_order_version":FEATURE_ORDER_VERSION,"feature_schema_version":feature_schema["schema_version"],"feature_count":len(feature_order),"features":[{"index":i,"name":name} for i,name in enumerate(feature_order)]}
    feature_order_path=output/"feature_order_v1.json";write_json(feature_order_path,feature_order_doc)
    state={"preprocessing_version":PREPROCESSING_VERSION,"dataset_version":manifest["dataset_version"],"feature_schema_version":feature_schema["schema_version"],"label_schema_version":label_schema["schema_version"],"fitted_on":"training partition only","training_sample_count":expected["train"],"count_features":normalizer.parameters,"log_transform":"log1p","constant_feature_rule":"map normalized count feature to 0.0","out_of_range_policy":"allow values below 0 or above 1; never refit or clip","binary_features":list(BINARY_FEATURES),"category_one_hot":list(CATEGORY_FEATURES),"severity_one_hot":list(SEVERITY_FEATURES),"cyclical_features":["hour_sin","hour_cos","weekday_sin","weekday_cos"]}
    state_path=output/"preprocessing_state_v1.json";write_json(state_path,state)
    artifact_paths={};artifact_hashes={}
    for name,(X,y,sample_ids,scenario_ids) in built.items():
        path=output/f"{name}_matrix_v1.npz";artifact_paths[name]=path;artifact_hashes[name]=write_deterministic_npz(path,{"X":X,"y":y,"sample_ids":sample_ids,"scenario_ids":scenario_ids})
    summary={"preprocessing_version":PREPROCESSING_VERSION,"descriptive_statistics":{name:stats(values[0],feature_order) for name,values in built.items()},"out_of_range_against_training":out_of_range,"validation":validations,"all_zero_training_features":[name for i,name in enumerate(feature_order) if np.all(built["train"][0][:,i]==0)],"constant_training_features":[name for i,name in enumerate(feature_order) if np.all(built["train"][0][:,i]==built["train"][0][0,i])],"almost_constant_training_features":[name for i,name in enumerate(feature_order) if max(Counter(built["train"][0][:,i]).values())/expected["train"]>=.99],"training_shortcut_risk":audit_shortcuts(records["train"]),"model_metrics_calculated":False,"test_used_for_fitting_or_optimization":False}
    summary_path=(root/"metrics/preprocessing_v1_summary.json" if output_dir is None else output.parent/"preprocessing_v1_summary.json");write_json(summary_path,summary)
    processed_manifest={"preprocessing_version":PREPROCESSING_VERSION,"dataset_version":manifest["dataset_version"],"feature_schema_version":feature_schema["schema_version"],"label_schema_version":label_schema["schema_version"],"train_sample_count":expected["train"],"validation_sample_count":expected["validation"],"test_sample_count":expected["test"],"feature_count":len(feature_order),"feature_order_hash":sha256_file(feature_order_path),"training_matrix_shape":list(built["train"][0].shape),"validation_matrix_shape":list(built["validation"][0].shape),"test_matrix_shape":list(built["test"][0].shape),"preprocessing_state_hash":sha256_file(state_path),"train_matrix_hash":artifact_hashes["train"],"validation_matrix_hash":artifact_hashes["validation"],"test_matrix_hash":artifact_hashes["test"],"source_train_hash":source_hashes["train"],"source_validation_hash":source_hashes["validation"],"source_test_hash":source_hashes["test"],"summary_hash":sha256_file(summary_path),"fitted_on":"training partition only","external_model_used":False,"external_dataset_used":False,"test_set_status":"transformed with frozen training parameters; LOCKED and not used for optimization","manifest_self_hash":"not stored; avoids circular self-hash"}
    processed_manifest_path=output/"processed_manifest_v1.json";write_json(processed_manifest_path,processed_manifest)
    return processed_manifest,state,summary,built


def main():
    manifest,_,_,_=build();print(json.dumps({"train_shape":manifest["training_matrix_shape"],"validation_shape":manifest["validation_matrix_shape"],"test_shape":manifest["test_matrix_shape"]},sort_keys=True))
if __name__=="__main__":main()
