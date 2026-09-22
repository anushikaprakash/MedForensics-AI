"""Prepared one-time Phase 3 evaluator. Do not execute during Phase 2.5."""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from self_ai.src.baselines.metrics import classification_metrics
from self_ai.v2.phase2_training import LABELS, V2, _forward, load_candidate, load_split, normal_control, sha256

FREEZE=V2/"release_candidate/pretest_freeze_manifest.json"; ACCESS=V2/"config/locked_test_access.json"
def read(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def write(path,value): Path(path).write_text(json.dumps(value,indent=2,sort_keys=True)+"\n",encoding="utf-8")
def evaluate_arrays(X,y):
    p,_,_=_forward(X,load_candidate(V2/"release_candidate")); pred=p.argmax(axis=1); metrics=classification_metrics(y,pred,LABELS); metrics["normal_control"]=normal_control(metrics); return metrics
def verify_freeze():
    manifest=read(FREEZE); mapping={"weights":V2/"release_candidate/weights.json","selected_configuration":V2/"models/phase2/selected_configuration.json","preprocessing":V2/"artifacts/preprocessing_state_v2.json","feature_schema":V2/"config/feature_schema_v2.json","label_map":V2/"config/label_map_v2.json","train":V2/"data/train/train_v2.jsonl","validation":V2/"data/validation/validation_v2.jsonl","locked_test":V2/"data/locked_test/locked_test_v2.jsonl","dataset_manifest":V2/"dataset_manifest_v2.json","training_history":V2/"release_candidate/training_history.json","validation_metrics":V2/"release_candidate/validation_metrics.json"}
    checks={key:sha256(path)==manifest["sha256"][key] for key,path in mapping.items()}
    if not all(checks.values()): raise RuntimeError(f"pre-test freeze integrity failure: {checks}")
    return manifest
def dry_run():
    verify_freeze(); X,y,_=load_split("validation"); return evaluate_arrays(X[:256],y[:256])
def execute_once():
    verify_freeze(); access=read(ACCESS)
    if access.get("access_allowed") is not True: raise PermissionError("research governance has not authorized Phase 3")
    if access.get("access_count") != 0 or access.get("first_access_at") is not None: raise PermissionError("one-time locked-test evaluation already spent")
    # Only this explicitly authorized function may open the locked partition.
    path=V2/"data/locked_test/locked_test_v2.jsonl"; schema=read(V2/"config/feature_schema_v2.json"); order=schema["ordered_features"]
    rows=[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    X=np.asarray([[r["features"][f] for f in order] for r in rows],dtype=np.float64); y=np.asarray([r["target"]["label_id"] for r in rows],dtype=np.int64)
    state=read(V2/"artifacts/preprocessing_state_v2.json")
    for i,f in enumerate(order):
        if f in state["count_features"]:
            b=state["count_features"][f]; X[:,i]=np.log1p(X[:,i]); width=b["maximum"]-b["minimum"]; X[:,i]=(X[:,i]-b["minimum"])/width if width else 0.0
    metrics=evaluate_arrays(X,y); out=V2/"metrics/locked_test_v2.json"; out.parent.mkdir(parents=True,exist_ok=True); write(out,metrics)
    access.update({"access_allowed":False,"access_count":1,"first_access_at":datetime.now(timezone.utc).isoformat(),"results_sha256":sha256(out)}); write(ACCESS,access); return metrics
def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--dry-run-validation",action="store_true"); parser.add_argument("--execute-once",action="store_true"); args=parser.parse_args()
    if args.dry_run_validation == args.execute_once: parser.error("choose exactly one mode")
    print(json.dumps(dry_run() if args.dry_run_validation else execute_once(),sort_keys=True))
if __name__=="__main__": main()
