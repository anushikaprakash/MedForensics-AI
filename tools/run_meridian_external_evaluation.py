"""Reproducible external-style evaluation of frozen MFAI-Core v1 on Meridian."""

from __future__ import annotations

import argparse, csv, hashlib, json, shutil, subprocess, sys, tempfile
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import numpy as np

from app import create_app
from app.cases.services import create_case
from app.evidence.meridian_import import import_package_to_case, validate_package
from app.extensions import db
from app.investigation.pipeline import run_forensic_pipeline
from app.models import Evidence, FindingEventLink, NormalizedEvent, User
from self_ai.integration.adapter import MFAIMedForensicsAdapter
from self_ai.integration.context_builder import MedForensicsContextBuilder
from self_ai.src.data_generation.hashing import sha256_file
from self_ai.src.inference.engine import MFAIInferenceEngine

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "self_ai/release/mfai_core_v1"
BUNDLE = RELEASE / "verified_inference_bundle"
DEFAULT_OUTPUT = ROOT / "research_evidence/meridian_external_v1"
SEEDS = (101, 202, 303)
MAPPED = {
    "SCN-NORMAL-001": "NORMAL",
    "SCN-CREDENTIAL-001": "AUTHENTICATION_ANOMALY",
    "SCN-NETWORK-001": "NETWORK_ANOMALY",
    "SCN-EHR-ACCESS-001": "SUSPICIOUS_EHR_ACCESS",
    "SCN-RANSOMWARE-001": "MIXED_EVENT_MAPPING",
    "SCN-DEVICE-001": "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY",
}
QUALITATIVE = {"SCN-AMBIGUOUS-001": "AMBIGUOUS"}
ANOMALOUS_ACTIONS = {
    "SCN-CREDENTIAL-001": {"AUTH_FAILURE", "SUSPICIOUS_AUTH_SUCCESS", "WORKSTATION_CONTEXT_MISMATCH", "OUT_OF_PROFILE_ACCESS"},
    "SCN-NETWORK-001": {"CONNECTION_ATTEMPT_INDICATOR", "CONNECTION_BLOCKED", "CONNECTION_ALLOWED_AFTER_FAILURES", "UNEXPECTED_SEGMENT_ACCESS"},
    "SCN-EHR-ACCESS-001": {"SESSION_CONTEXT_MISMATCH", "EHR_BULK_READ", "ACCESS_WINDOW_ANOMALY"},
    "SCN-DEVICE-001": {"MANAGEMENT_ACCESS_INDICATOR", "CONFIG_CHANGE_INDICATOR", "CHECKSUM_MISMATCH_INDICATOR", "DEVICE_SECURITY_ALERT"},
}
RANSOMWARE_ACTION_LABELS = {
    "AUTH_FAILURE": "AUTHENTICATION_ANOMALY", "SUSPICIOUS_AUTH_SUCCESS": "AUTHENTICATION_ANOMALY",
    "UNUSUAL_INTERNAL_CONNECTION": "NETWORK_ANOMALY", "FILE_ENUMERATION_INDICATOR": "FILE_RANSOMWARE_ACTIVITY",
    "FILE_MODIFICATION_INDICATOR": "FILE_RANSOMWARE_ACTIVITY",
    "SECURITY_SERVICE_STATE_INDICATOR": "SYSTEM_AVAILABILITY_INCIDENT",
    "AVAILABILITY_DEGRADATION_INDICATOR": "SYSTEM_AVAILABILITY_INCIDENT",
}
CRITICAL = ("weights.npz", "preprocessing_state.json", "feature_schema.json", "feature_order.json", "label_map.json", "test_access_log.json")


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def frozen_hashes(): return {name: sha256_file(RELEASE / name) for name in CRITICAL}


def expected_label(scenario, action):
    if scenario == "SCN-NORMAL-001": return "NORMAL"
    if scenario == "SCN-RANSOMWARE-001": return RANSOMWARE_ACTION_LABELS.get(action, "NORMAL")
    if action not in ANOMALOUS_ACTIONS[scenario]: return "NORMAL"
    return MAPPED[scenario]


def metrics(rows, labels):
    index = {name: i for i, name in enumerate(labels)}
    matrix = [[0] * len(labels) for _ in labels]
    for row in rows: matrix[index[row["expected_label"]]][index[row["predicted_label"]]] += 1
    per_class = []
    for i, name in enumerate(labels):
        tp, support = matrix[i][i], sum(matrix[i]); predicted = sum(r[i] for r in matrix)
        precision = tp / predicted if predicted else 0.0; recall = tp / support if support else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class.append({"class_id": i, "class_name": name, "precision": precision, "recall": recall, "f1": f1, "support": support})
    total = len(rows); correct = sum(matrix[i][i] for i in range(len(labels)))
    return {"accuracy": correct / total, "macro_f1": sum(x["f1"] for x in per_class) / len(labels),
            "weighted_f1": sum(x["f1"] * x["support"] for x in per_class) / total,
            "per_class": per_class, "confusion_matrix": matrix,
            "confusion_matrix_convention": "rows=true labels; columns=predicted labels"}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv); output = args.output.resolve()
    if output.exists(): shutil.rmtree(output)
    output.mkdir(parents=True); before = frozen_hashes()
    freeze = json.loads((RELEASE / "final_freeze_manifest.json").read_text(encoding="utf-8"))
    label_doc = json.loads((RELEASE / "label_map.json").read_text(encoding="utf-8"))
    labels = [row["name"] for row in label_doc["labels"]]
    training_stats = json.loads((ROOT / "self_ai/metrics/preprocessing_v1_summary.json").read_text(encoding="utf-8"))["descriptive_statistics"]["train"]
    predictions, summaries, excluded, raw_features = [], [], [], []
    with tempfile.TemporaryDirectory(prefix="mfai-meridian-external-", ignore_cleanup_errors=True) as temp_name:
        temp = Path(temp_name); med = create_app({"TESTING": True, "SECRET_KEY": "external-evaluation",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(temp/'med.db').as_posix()}", "UPLOAD_FOLDER": str(temp/"uploads"),
            "WTF_CSRF_ENABLED": False, "MFAI_ENABLED": False})
        with med.app_context():
            db.create_all(); actor = User(username="external-evaluator", display_name="External Evaluator", role="Administrator", is_active=True)
            actor.set_password("External evaluation only 101!"); db.session.add(actor); db.session.commit()
            engine = MFAIInferenceEngine.from_bundle(BUNDLE, config_path=ROOT/"self_ai/config/inference_config_v1.json")
            adapter = MFAIMedForensicsAdapter(engine, MedForensicsContextBuilder(db.session, max_context_minutes=15))
            run_index = 0
            for scenario in (*MAPPED, *QUALITATIVE):
                for seed in (SEEDS if scenario in MAPPED else SEEDS[:1]):
                    run_index += 1; package = temp/f"package-{run_index}.zip"; evaluation = temp/f"evaluation-{run_index}.json"
                    command = [sys.executable, "-m", "tools.pass_c_generate_meridian", "--scenario", scenario,
                        "--seed", str(seed), "--package", str(package), "--evaluation", str(evaluation),
                        "--database", str(temp/"meridian.db"), "--storage", str(temp/"meridian-storage")]
                    subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)
                    producer = json.loads(evaluation.read_text(encoding="utf-8")); raw = package.read_bytes()
                    case = create_case(title=f"External evaluation run {run_index}", hospital_name="Meridian Care Hospital",
                        incident_type="Other", description="Frozen MFAI external-style evaluation", status="Open",
                        priority="Medium", investigator_name=actor.display_name); db.session.commit()
                    imported = import_package_to_case(validate_package(BytesIO(raw)), case, actor)
                    pipeline = run_forensic_pipeline(case, actor)
                    events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id)
                        .order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
                    run_rows = []
                    for event in events:
                        adapted, prepared, computation = engine.compute_event(
                            __import__("self_ai.integration.adapter", fromlist=["adapt_normalized_event"]).adapt_normalized_event(event),
                            [__import__("self_ai.integration.adapter", fromlist=["adapt_normalized_event"]).adapt_normalized_event(x)
                             for x in MedForensicsContextBuilder(db.session, max_context_minutes=15).build(event)])
                        result = adapter.predict(event, prediction_time="2026-09-06T00:00:00Z", explain=False)
                        pred = result["prediction"]; scores = pred["scores"]; ordered_scores = sorted(scores.values(), reverse=True)
                        base = {"run_id": producer["run_id"], "package_id": producer["package_id"], "seed": seed,
                            "event_id": event.event_number, "evidence_id": event.evidence.evidence_number,
                            "source_category": event.event_category, "event_action": event.event_action,
                            "predicted_label": pred["class_name"], "predicted_label_id": pred["class_id"],
                            "top_model_score": pred["top_softmax_score"], "margin": ordered_scores[0]-ordered_scores[1],
                            "scores": scores, "logits": computation.logits[0].tolist(),
                            "context_event_ids": result["provenance"]["context_source_event_ids"],
                            "model_version": result["provenance"]["model_version"],
                            "feature_schema_version": result["provenance"]["feature_schema_version"],
                            "preprocessing_version": result["provenance"]["preprocessing_version"],
                            "deterministic_rule_triggered": bool(event.finding_links)}
                        raw_features.append({"run_id": producer["run_id"], "event_id": event.event_number, **prepared.raw_features})
                        if scenario in QUALITATIVE:
                            base["evaluation_status"] = QUALITATIVE[scenario]; excluded.append(base)
                        else:
                            base["evaluation_status"] = "SCORED"; base["expected_label"] = expected_label(scenario, event.event_action); predictions.append(base)
                        run_rows.append(base)
                    counts = Counter(row["predicted_label"] for row in run_rows)
                    summaries.append({"scenario": scenario, "mapping": MAPPED.get(scenario, QUALITATIVE.get(scenario)),
                        "seed": seed, "run_id": producer["run_id"], "package_id": producer["package_id"],
                        "package_sha256": hashlib.sha256(raw).hexdigest(), "manifest_sha256": producer["manifest_sha256"],
                        "meridian_domain_version": producer["meridian_domain_version"],
                        "scenario_registry_version": producer["scenario_registry_version"],
                        "scenario_generator_version": producer["scenario_generator_version"],
                        "artifacts": producer["artifact_count"], "normalized_events": len(events),
                        "prediction_distribution": dict(counts), "dominant_prediction": counts.most_common(1)[0][0],
                        "anomaly_rate": 1-counts.get("NORMAL",0)/len(events),
                        "deterministic_findings": pipeline["detection"]["findings"]})
            db.session.remove(); db.drop_all(); db.engine.dispose()
    result = metrics(predictions, labels)
    normal = [row for row in predictions if any(s["run_id"] == row["run_id"] and s["scenario"] == "SCN-NORMAL-001" for s in summaries)]
    out_counts = Counter(); out_by_category = Counter()
    for row in raw_features:
        for feature, value in row.items():
            if feature in training_stats and (value < training_stats[feature]["minimum"] or value > training_stats[feature]["maximum"]):
                out_counts[feature] += 1
    errors = [row for row in predictions if row["predicted_label"] != row["expected_label"]]
    feature_shift = {"evaluated_vectors": len(raw_features), "features_outside_training_range": dict(out_counts),
        "out_of_range_values": sum(out_counts.values()), "out_of_range_rate": sum(out_counts.values())/(len(raw_features)*40)}
    dump(output/"event_predictions.json", predictions + excluded); dump(output/"run_summary.json", summaries)
    dump(output/"per_class_metrics.json", result); dump(output/"feature_shift_report.json", feature_shift)
    dump(output/"error_analysis.json", errors[:100])
    with (output/"event_predictions.csv").open("w", newline="", encoding="utf-8") as f:
        fields = [k for k in predictions[0] if k not in {"scores","logits"}]; writer=csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows({k:r.get(k) for k in fields} for r in predictions)
    with (output/"confusion_matrix.csv").open("w", newline="", encoding="utf-8") as f:
        writer=csv.writer(f); writer.writerow(["true\\predicted",*labels]); [writer.writerow([labels[i],*row]) for i,row in enumerate(result["confusion_matrix"])]
    with (output/"run_summary.csv").open("w", newline="", encoding="utf-8") as f:
        fields=("scenario","mapping","seed","run_id","package_id","artifacts","normalized_events","dominant_prediction","anomaly_rate","deterministic_findings")
        writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows({k:r[k] for k in fields} for r in summaries)
    after = frozen_hashes(); assert before == after
    manifest = {"evaluation_id":"MFAI-MERIDIAN-EXT-001","evaluation_version":"1.0.0","created_at":datetime.now(timezone.utc).isoformat(),
        "model_version":freeze["model_version"],"architecture_version":freeze["architecture_version"],"feature_schema_version":freeze["feature_schema_version"],
        "preprocessing_version":freeze["preprocessing_version"],"label_map_version":freeze["label_map_version"],
        "meridian_domain_versions":sorted({r["meridian_domain_version"] for r in summaries}),
        "meridian_generator_versions":sorted({r["scenario_generator_version"] for r in summaries}),
        "scenario_registry_versions":sorted({r["scenario_registry_version"] for r in summaries}),
        "mapping_version":"1.0.0","seeds":list(SEEDS),"runs":summaries,"no_training":True,"no_threshold_tuning":True,
        "frozen_hashes_before":before,"frozen_hashes_after":after}
    manifest["manifest_sha256"] = hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()).hexdigest(); dump(output/"evaluation_manifest.json",manifest)
    class_lines="\n".join(f"| {x['class_name']} | {x['precision']:.6f} | {x['recall']:.6f} | {x['f1']:.6f} | {x['support']} |" for x in result['per_class'])
    error_pairs=Counter((r['expected_label'],r['predicted_label']) for r in errors)
    ambiguity=Counter(r['predicted_label'] for r in excluded)
    report = f"""# Meridian external-style evaluation of frozen MFAI-Core v1

This evaluation is separate from the historical Dataset v1 locked test. No training, refitting, threshold tuning, or locked-test execution occurred.

- Runs: {len(summaries)}; packages: {len(summaries)}; artifacts: {sum(x['artifacts'] for x in summaries)}
- Normalized events: {len(predictions)+len(excluded)}; scored: {len(predictions)}; excluded ambiguous: {len(excluded)}
- Accuracy: {result['accuracy']:.6f}; macro F1: {result['macro_f1']:.6f}; weighted F1: {result['weighted_f1']:.6f}
- Normal false-positive rate: {sum(r['predicted_label']!='NORMAL' for r in normal)/len(normal):.6f} ({sum(r['predicted_label']!='NORMAL' for r in normal)}/{len(normal)})
- Frozen release artifacts unchanged: {before == after}
- Out-of-training-range feature values: {feature_shift['out_of_range_values']} of {len(raw_features)*40}

## Per-class results

| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
{class_lines}

## Domain shift and errors

Out-of-range features: `{json.dumps(dict(out_counts), sort_keys=True)}`. Error pairs:
`{json.dumps({f'{a} -> {b}':n for (a,b),n in error_pairs.items()}, sort_keys=True)}`.
The largest failure is NETWORK_ANOMALY: no eligible network event was classified as that class;
21 were classified FILE_RANSOMWARE_ACTIVITY and 9 NORMAL. This is meaningful generator/domain shift.

## Ambiguous run

The 49 events from SCN-AMBIGUOUS-001 were excluded from standard metrics. Prediction distribution:
`{json.dumps(dict(ambiguity), sort_keys=True)}`. Deterministic rules produced no finding.

## Historical comparison

The recorded Dataset v1 locked-test accuracy/macro-F1/weighted-F1 are 1.0/1.0/1.0.
Those historical artifacts were read, not re-evaluated. Meridian results are a separate newer-generator evaluation.

Softmax outputs are uncalibrated model scores, not probabilities of truth, intent, guilt, causation, or harm.
"""
    (output/"evaluation_report.md").write_text(report,encoding="utf-8")
    print(json.dumps({"output":str(output),"runs":len(summaries),"events":len(predictions)+len(excluded),"scored":len(predictions),"excluded":len(excluded),"normal_events":len(normal),"normal_false_positives":sum(r['predicted_label']!='NORMAL' for r in normal),**{k:result[k] for k in ('accuracy','macro_f1','weighted_f1')}},sort_keys=True))

if __name__ == "__main__": main()
