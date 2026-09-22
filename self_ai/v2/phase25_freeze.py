"""Create the MFAI-Core v2 pre-locked-test release-candidate freeze."""
from __future__ import annotations
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from self_ai.v2.phase2_training import V2, sha256

SOURCE = V2 / "models/phase2/candidates/A1_UNWEIGHTED"
RELEASE = V2 / "release_candidate"

def read(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def write(path, value): Path(path).parent.mkdir(parents=True,exist_ok=True); Path(path).write_text(json.dumps(value,indent=2,sort_keys=True)+"\n",encoding="utf-8")

def freeze() -> dict:
    selected=read(V2/"models/phase2/selected_configuration.json"); comparison=read(V2/"models/phase2/candidate_comparison.json")
    if selected["selected_candidate"]!="A1_UNWEIGHTED" or selected["locked_test_evaluated"] is not False: raise RuntimeError("selected Phase 2 contract mismatch")
    access_path=V2/"config/locked_test_access.json"; access=read(access_path)
    if access["access_count"] != 0 or access["first_access_at"] is not None: raise PermissionError("locked test is no longer pristine")
    dataset=V2/"dataset_manifest_v2.json"; declared=read(dataset)["hashes"]
    paths={"train":V2/"data/train/train_v2.jsonl","validation":V2/"data/validation/validation_v2.jsonl","locked_test":V2/"data/locked_test/locked_test_v2.jsonl"}
    actual={key:sha256(path) for key,path in paths.items()}
    if actual != {key:declared[key] for key in actual}: raise RuntimeError("v2 dataset hash mismatch; freeze refused")
    if RELEASE.exists(): shutil.rmtree(RELEASE)
    RELEASE.mkdir(parents=True)
    for name in ("weights.json","architecture.json","training_config.json","training_history.json","validation_metrics.json","class_weights.json","contracts.json","artifact_hashes.json"):
        shutil.copy2(SOURCE/name, RELEASE/name)
    metrics=read(SOURCE/"validation_metrics.json"); architecture=read(SOURCE/"architecture.json"); config=read(SOURCE/"training_config.json")
    manifest={"manifest_version":"2.5.0","model_name":"MFAI-Core v2 Pre-Test Candidate","model_version":"2.0.0-rc1-pretest","candidate_id":"A1_UNWEIGHTED","status":"IMMUTABLE PRE-LOCKED-TEST RELEASE CANDIDATE","architecture":architecture["architecture"],"parameter_count":architecture["parameter_count"],"training_seed":config["seed"],"selected_best_epoch":next(x["best_epoch"] for x in comparison if x["candidate_id"]=="A1_UNWEIGHTED"),"selection_metric":"Validation Macro F1","selection_timestamp":datetime.now(timezone.utc).isoformat(),"locked_test_accessed":False,"locked_test_access_count":0,"post_test_modification_rule":"No architecture, weights, preprocessing, features, class weights, thresholds, or candidate-selection changes; future work requires a new version/protocol.","validation_metrics":{"accuracy":metrics["accuracy"],"macro_f1":metrics["macro_f1"],"weighted_f1":metrics["weighted_f1"],"normal_false_positive_rate":metrics["normal_control"]["normal_false_positive_rate"],"network_recall":metrics["per_class"][2]["recall"]},"sha256":{"weights":sha256(RELEASE/"weights.json"),"selected_configuration":sha256(V2/"models/phase2/selected_configuration.json"),"preprocessing":sha256(V2/"artifacts/preprocessing_state_v2.json"),"feature_schema":sha256(V2/"config/feature_schema_v2.json"),"label_map":sha256(V2/"config/label_map_v2.json"),"train":actual["train"],"validation":actual["validation"],"locked_test":actual["locked_test"],"dataset_manifest":sha256(dataset),"training_history":sha256(RELEASE/"training_history.json"),"validation_metrics":sha256(RELEASE/"validation_metrics.json")}}
    write(RELEASE/"pretest_freeze_manifest.json",manifest)
    report="""# MFAI-Core v2 Pre-Test Selection Report\n\nA1_UNWEIGHTED was selected using TRAIN and VALIDATION only. It achieved the highest validation macro F1 (0.979043), zero NORMAL-to-anomaly false positives, strong minority behavior, and used only 1,375 parameters. NETWORK recall remains limited to 0.75. Balanced variants reached 1.00 NETWORK recall but were rejected because each produced 43 NORMAL-to-NETWORK errors (2.21% of NORMAL validation samples) and lower macro F1 (0.960717). Locked Test was not accessed. This candidate is immutable for Phase 3.\n"""
    (RELEASE/"SELECTION_REPORT.md").write_text(report,encoding="utf-8")
    access.update({"model_selection_complete":True,"configuration_frozen":True,"preprocessing_frozen":True,"feature_schema_frozen":True,"pretest_freeze_manifest":str((RELEASE/"pretest_freeze_manifest.json").relative_to(V2))})
    write(access_path,access)
    return manifest

if __name__=="__main__": print(json.dumps(freeze(),sort_keys=True))
