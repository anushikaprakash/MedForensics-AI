"""CLI and orchestration for reproducible MFAI Synthetic Dataset v1."""

import argparse
from collections import Counter
import json
from pathlib import Path

from . import DATASET_VERSION, GENERATOR_VERSION
from .duplicate_audit import audit
from .event_annotator import annotate
from .features import extract_features
from .hashing import canonical_json, record_hash, sha256_file
from .manifest import build_manifest, build_validation
from .scenario_runner import FAMILY_PLANS, generate_instance
from .shortcut_audit import audit_shortcuts
from .split_manager import assign_splits
from .validators import validate_records


def project_root(): return Path(__file__).resolve().parents[2]
def _write_jsonl(path, rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("".join(canonical_json(row)+"\n" for row in rows),encoding="utf-8",newline="\n")
def _write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")


def build_records(seed=260816,target_samples=14000):
    families=list(FAMILY_PLANS); instances=[]; total=0; index=1
    # Weighted cycle gives ransomware enough file-event coverage while retaining every family.
    cycle=families+["SF-RANSOMWARE-PROGRESSION"]*3+["SF-AUTHENTICATION-SEQUENCE","SF-NETWORK-ACTIVITY","SF-EHR-ACCESS","SF-MEDICAL-DEVICE-CONFIGURATION","SF-SYSTEM-AVAILABILITY"]
    while total<target_samples:
        family=cycle[(index-1)%len(cycle)]; capacity=sum(count for _,count in FAMILY_PLANS[family]); remaining=target_samples-total
        instance=generate_instance(family,seed+index*7919,index,min(capacity,remaining)); instances.append(instance);total+=len(instance["events"]);index+=1
    splits=assign_splits(instances,seed); records=[]; sample_number=1
    for instance in instances:
        history=[]
        for event in instance["events"]:
            annotation=annotate(event); observable={"event_timestamp":event["timestamp"],"source_system":event["source_system"],**event["observable"]}
            features=extract_features(event,history)
            source_hash=record_hash(observable)
            records.append({"sample_id":f"MFAI-EVT-{sample_number:08d}","observable":observable,"features":features,"target":{k:annotation[k] for k in ("label_id","label_name","annotation_basis")},"provenance":{"synthetic":True,"scenario_family_id":instance["family_id"],"scenario_instance_id":instance["scenario_instance_id"],"replay_lineage_id":instance["replay_lineage_id"],"source_scenario_code":instance["source_scenario_code"],"source_event_id":event["source_event_id"],"synthetic_environment_id":instance["environment_id"],"generation_seed":instance["seed"],"generator_version":GENERATOR_VERSION,"annotation_rule_version":annotation["annotation_rule_version"],"ground_truth_event_role":annotation["ground_truth_event_role"],"source_record_hash":source_hash},"split":splits[instance["scenario_instance_id"]],"versions":{"dataset":DATASET_VERSION,"feature_schema":"1.0.0","label_schema":"1.0.0","scenario_schema":"1.0.0","dataset_schema":"1.1.0","generator":GENERATOR_VERSION}})
            history.append(event);sample_number+=1
    return records,instances


def generate_release(output_root=None,seed=260816,target_samples=14000):
    root=Path(output_root) if output_root else project_root()/"data"; records,instances=build_records(seed,target_samples)
    feature_schema=json.loads((project_root()/"config/feature_schema_v1.json").read_text(encoding="utf-8"));validate_records(records,[x["name"] for x in feature_schema["features"]])
    paths={"raw":root/"raw/mfai_events_raw_v1.jsonl","train":root/"train/train_v1.jsonl","validation":root/"validation/validation_v1.jsonl","test":root/"test/test_v1.jsonl"}
    _write_jsonl(paths["raw"],records)
    for split in ("train","validation","test"):_write_jsonl(paths[split],[r for r in records if r["split"]==split])
    duplicates=audit(records)
    if any(duplicates["group_overlap"][kind][key] for kind in ("scenario","replay_lineage") for key in duplicates["group_overlap"][kind]): raise ValueError("Cross-split scenario leakage")
    if any(duplicates[key] for key in ("duplicate_sample_ids","duplicate_source_event_ids","exact_duplicate_raw_records")): raise ValueError("Blocking duplicate audit failure")
    config=project_root()/"config"; schema_paths={"feature_schema":config/"feature_schema_v1.json","label_map":config/"label_map_v1.json","scenario_schema":config/"scenario_schema_v1.json","dataset_schema":config/"dataset_schema_v1_1.json"}
    source_dir=Path(__file__).parent; generator_hashes={p.name:sha256_file(p) for p in sorted(source_dir.glob("*.py"))}
    shortcuts=audit_shortcuts(records)
    manifest=build_manifest(records,paths,schema_paths,seed,duplicates,generator_hashes,shortcuts);_write_json(root/"dataset_manifest.json",manifest)
    metrics_root = root.parent / "metrics" if output_root else project_root() / "metrics"
    report=build_validation(records,manifest,duplicates);_write_json(metrics_root/"dataset_v1_validation.json",report)
    return manifest,report,records,instances


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--seed",type=int,default=260816);parser.add_argument("--target-samples",type=int,default=14000);parser.add_argument("--output-root",type=Path)
    args=parser.parse_args();manifest,_,_,_=generate_release(args.output_root,args.seed,args.target_samples);print(json.dumps({"total_samples":manifest["total_samples"],"class_counts":manifest["class_counts_total"]},sort_keys=True))
if __name__=="__main__": main()
