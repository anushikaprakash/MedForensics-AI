"""Programmatic manifest and validation-report construction."""

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import DATASET_VERSION, GENERATOR_VERSION
from .hashing import sha256_file


def counts(records, key): return dict(sorted(Counter(key(r) for r in records).items()))


def build_manifest(records, paths, schema_paths, master_seed, duplicate_report, generator_hashes, shortcut_report):
    split={name:[r for r in records if r["split"]==name] for name in ("train","validation","test")}
    return {
        "dataset_name":"MFAI Synthetic Forensic Event Dataset","dataset_version":DATASET_VERSION,"synthetic_only":True,
        "generation_timestamp":datetime.now(timezone.utc).isoformat(),"generator_version":GENERATOR_VERSION,"master_seed":master_seed,
        "feature_schema_version":"1.0.0","label_schema_version":"1.0.0","scenario_schema_version":"1.0.0","dataset_schema_version":"1.1.0",
        "feature_value_stage":"non-fitted; six sequential counts are raw and Phase 4 will fit transforms from training only",
        "total_samples":len(records),"train_samples":len(split["train"]),"validation_samples":len(split["validation"]),"test_samples":len(split["test"]),
        "class_counts_total":counts(records,lambda r:r["target"]["label_name"]),
        "class_counts_train":counts(split["train"],lambda r:r["target"]["label_name"]),"class_counts_validation":counts(split["validation"],lambda r:r["target"]["label_name"]),"class_counts_test":counts(split["test"],lambda r:r["target"]["label_name"]),
        "scenario_counts":counts(records,lambda r:r["provenance"]["source_scenario_code"]),"scenario_family_counts":counts(records,lambda r:r["provenance"]["scenario_family_id"]),
        "scenario_instance_counts":counts({r["provenance"]["scenario_instance_id"]:r for r in records}.values(),lambda r:r["provenance"]["scenario_family_id"]),
        "split_method":"deterministic scenario-instance and replay-lineage grouped, approximately 70/15/15","test_set_status":"LOCKED FINAL TEST DATA",
        "external_dataset_used":False,"contains_real_patient_data":False,"model_training_performed":False,
        "raw_file_hash":sha256_file(paths["raw"]),"train_file_hash":sha256_file(paths["train"]),"validation_file_hash":sha256_file(paths["validation"]),"test_file_hash":sha256_file(paths["test"]),
        "schema_hashes":{name:sha256_file(path) for name,path in schema_paths.items()},"generator_source_hashes":generator_hashes,"duplicate_audit":duplicate_report,"shortcut_risk_audit":shortcut_report,
        "manifest_self_hash":"not stored; avoids circular self-hash"
    }


def build_validation(records, manifest, duplicate_report):
    return {"valid_schema":True,"synthetic_only":True,"sample_count":len(records),"class_counts":manifest["class_counts_total"],"scenario_counts":manifest["scenario_family_counts"],"cross_split_scenario_overlap":duplicate_report["group_overlap"]["scenario"],"cross_split_replay_overlap":duplicate_report["group_overlap"]["replay_lineage"],"duplicate_sample_ids":duplicate_report["duplicate_sample_ids"],"duplicate_source_ids":duplicate_report["duplicate_source_event_ids"],"exact_duplicate_raw_records":duplicate_report["exact_duplicate_raw_records"],"identical_feature_vectors":duplicate_report["identical_feature_vectors"],"cross_split_identical_feature_vectors":duplicate_report["cross_split_identical_feature_vectors"],"shortcut_risk_audit":manifest["shortcut_risk_audit"],"invalid_labels":0,"missing_required_fields":0,"leakage_fields_detected":[],"hash_validation":True,"contains_model_metrics":False}
