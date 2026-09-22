"""Orchestration that calls the existing v1 forensic pipeline for research runs."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

from flask import current_app
from sqlalchemy import text
from werkzeug.datastructures import FileStorage

from app.cases.services import create_case
from app.extensions import db
from app.models import (
    AIAnalysisRun, AIInsight, Claim, Evidence, FindingEventLink, ForensicFinding,
    NormalizedEvent, ParsingRun, ReportGenerationRun, TimelineEntry, TimelineRun,
    VerificationRun,
)
from app.version import APP_VERSION

from .ai_metrics import calculate_ai_metrics
from .benchmark_engine import benchmark
from .constants import DATASET_SIZES
from .exporters import canonical_json, experiment_payload, reproducibility_manifest
from .models import (
    Experiment, ExperimentRun, GroundTruthRecord, MetricResult,
    ResearchErrorAnalysis, SyntheticScenario,
)
from .scenario_generator import generate_scenario_dataset
from .scenario_registry import SOURCE_FILES, get_scenario, list_scenarios
from .validators import safe_artifact_directory, safe_output_directory, validate_configuration


class ResearchServiceError(RuntimeError):
    pass


def ensure_research_allowed():
    if not current_app.config.get("RESEARCH_ENABLED"):
        raise ResearchServiceError("The research framework is disabled in this environment.")


def _reference(kind, prefix, width, now=None):
    year = (now or datetime.now(timezone.utc)).year
    value = db.session.execute(text(
        "INSERT INTO research_sequences(kind,year,last_number) VALUES(:kind,:year,1) "
        "ON CONFLICT(kind,year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"kind": kind, "year": year}).scalar_one()
    return f"{prefix}-{year}-{value:0{width}d}"


def generate_experiment_reference():
    return _reference("experiment", "EXP", 4)


def generate_run_reference():
    return _reference("run", "RUN", 6)


def sync_scenarios():
    created = 0
    for metadata in list_scenarios():
        row = db.session.scalar(db.select(SyntheticScenario).where(SyntheticScenario.scenario_code == metadata.code))
        if row is None:
            row = SyntheticScenario(scenario_code=metadata.code)
            db.session.add(row); created += 1
        row.name = metadata.name; row.category = metadata.category
        row.difficulty = metadata.difficulty; row.description = metadata.description
        row.expected_incident_type = metadata.expected_incident_type
        row.seed = 42; row.ground_truth_version = metadata.ground_truth_version
    db.session.commit()
    return created


def create_experiment(*, name, scenario_code, seed, run_count, dataset_size, ai_mode, replay_mode, modules, created_by, created_by_id=None, description=None, notes=None, experiment_type="Full Pipeline"):
    ensure_research_allowed(); sync_scenarios()
    clean_name = validate_configuration(name=name, seed=seed, run_count=run_count, dataset_size=dataset_size, ai_mode=ai_mode, replay_mode=replay_mode)
    scenario = db.session.scalar(db.select(SyntheticScenario).where(SyntheticScenario.scenario_code == scenario_code))
    if scenario is None:
        raise ResearchServiceError("The selected scenario is not registered.")
    experiment = Experiment(
        experiment_reference=generate_experiment_reference(), name=clean_name,
        description=(description or "").strip() or None, experiment_type=experiment_type,
        scenario_id=scenario.id, random_seed=int(seed), run_count=int(run_count),
        dataset_size=dataset_size, ai_mode=ai_mode, replay_mode=replay_mode,
        modules_json=json.dumps(sorted(set(modules))), application_version=APP_VERSION,
        created_by=(created_by or "Research Administrator")[:120], created_by_id=created_by_id,
        notes=(notes or "").strip() or None,
    )
    db.session.add(experiment); db.session.commit()
    return experiment


def generate_dataset(code, seed, output=None, overwrite=False, target_event_count=None):
    ensure_research_allowed()
    get_scenario(code)
    root = Path(current_app.config["RESEARCH_DATA_FOLDER"])
    target = safe_output_directory(root, output, code, seed)
    return generate_scenario_dataset(code, seed, target, target_event_count=target_event_count, overwrite=overwrite)


def _store_ground_truth(run, dataset):
    truth = dataset["ground_truth"]
    scenario_id = run.scenario_id
    records = []
    for event in truth["expected_events"]:
        fields = event["fields"]
        timestamp = fields.get("timestamp")
        records.append(GroundTruthRecord(
            scenario_id=scenario_id, experiment_run_id=run.id, truth_type="Event",
            reference_key=event["reference_key"], expected_value=json.dumps(fields, sort_keys=True),
            expected_timestamp=datetime.fromisoformat(timestamp.replace("Z", "+00:00")) if timestamp else None,
            expected_category=fields.get("event_category"), expected_severity=fields.get("severity"),
            metadata_json=json.dumps({"evidence_filename": event["evidence_filename"], "raw_reference": event["raw_reference"]}, sort_keys=True),
        ))
    for finding in truth["expected_findings"]:
        records.append(GroundTruthRecord(
            scenario_id=scenario_id, experiment_run_id=run.id, truth_type="Finding",
            reference_key=finding["reference_key"], expected_detection_rule=finding["rule_id"], metadata_json="{}",
        ))
    for claim in truth["expected_claim_results"]:
        records.append(GroundTruthRecord(
            scenario_id=scenario_id, experiment_run_id=run.id, truth_type="Claim",
            reference_key=claim["reference_key"], expected_value=claim["expected_result"],
            metadata_json=json.dumps({"claim_text": claim["claim_text"], "claim_type": claim["claim_type"]}, sort_keys=True),
        ))
    db.session.add_all(records); db.session.commit()


def _create_research_case(experiment, run):
    case = create_case(
        title=f"[RESEARCH] {experiment.scenario.scenario_code} {run.run_reference}",
        hospital_name="MedForensics Synthetic Research Hospital",
        incident_type=experiment.scenario.expected_incident_type,
        description=("[MEDFORENSICS_RESEARCH_CASE] Controlled synthetic benchmark. "
                     "No real hospital, patient, employee, credential, PHI, malware, or exploit content."),
        status="Under Investigation", priority="High",
        investigator_name=experiment.created_by, is_research_case=True,
    )
    db.session.commit(); run.case_id = case.id; db.session.commit()
    return case


def _upload(case, dataset, actor):
    from app.evidence.services import store_evidence_file
    from app.evidence.validators import validate_upload
    created = []
    evidence_dir = dataset["directory"] / "evidence"
    by_filename = {value[0]: value for value in SOURCE_FILES.values()}
    started = time.perf_counter()
    for item in dataset["evidence_manifest"]:
        filename = item["filename"]; _, evidence_type, source_system, mimetype = by_filename[filename]
        path = evidence_dir / filename
        with path.open("rb") as stream:
            upload = FileStorage(stream=stream, filename=filename, content_type=mimetype)
            metadata = validate_upload(upload, int(current_app.config["MAX_CONTENT_LENGTH"]))
            created.append(store_evidence_file(case.id, upload, metadata, {
                "evidence_type": evidence_type, "source_system": source_system,
                "description": "Deterministic Phase 13 synthetic research evidence.",
                "uploaded_by": actor, "notes": "Research case; fictional data only.",
            }))
    return created, int((time.perf_counter() - started) * 1000)


def _parse(case, evidence_items):
    from app.services.parsing_service import parse_evidence
    started = time.perf_counter(); runs = [parse_evidence(item) for item in evidence_items]
    events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id).order_by(NormalizedEvent.id)).all()
    evidence_names = {item.id: item.original_filename for item in evidence_items}
    predictions = [{
        "evidence_filename": evidence_names[event.evidence_id], "raw_reference": event.raw_reference,
        "timestamp": event.event_timestamp, "username": event.username, "ip_address": event.ip_address,
        "device_id": event.device_id, "hostname": event.hostname, "event_category": event.event_category,
        "event_action": event.event_action, "severity": event.severity, "description": event.description,
        "event_number": event.event_number,
    } for event in events]
    return runs, events, predictions, int((time.perf_counter() - started) * 1000)


def _timeline(case, evidence_names):
    from app.timeline.services import build_timeline
    started = time.perf_counter(); run = build_timeline(case)
    entries = [{
        "evidence_filename": evidence_names[entry.normalized_event.evidence_id],
        "raw_reference": entry.normalized_event.raw_reference,
        "timestamp": entry.displayed_timestamp, "sequence_number": entry.sequence_number,
    } for entry in run.entries]
    return run, entries, int((time.perf_counter() - started) * 1000)


def _detection(case):
    from app.detection.services import run_detection
    started = time.perf_counter(); run = run_detection(case)
    findings = [{
        "rule_id": finding.rule_id, "finding_number": finding.finding_number,
        "title": finding.title, "threshold": json.loads(finding.trigger_conditions),
        "supporting_events": [link.normalized_event.event_number for link in finding.event_links],
        "explanation": finding.explanation,
    } for finding in run.findings]
    return run, findings, int((time.perf_counter() - started) * 1000)


def _claims(case, expected_claims, actor):
    from app.claims.services import create_claim, run_verification
    started = time.perf_counter(); actual = []
    for item in expected_claims:
        claim = create_claim(case, item["claim_text"], item["claim_type"], actor, "Synthetic ground-truth claim")
        verification = run_verification(claim, actor)
        actual.append({"reference_key": item["reference_key"], "claim_number": claim.claim_number, "predicted_result": verification.system_result, "confidence": verification.overall_confidence, "verification_reference": verification.run_reference})
    return actual, int((time.perf_counter() - started) * 1000)


def _ai(case, ai_mode):
    if ai_mode == "Disabled": return None, 0
    from app.ai_assistant.provider import FakeAIProvider
    from app.ai_assistant.services import run_ai
    if ai_mode == "Configured Provider":
        if not current_app.config.get("AI_ENABLED"):
            raise ResearchServiceError("Configured-provider research requires explicit AI_ENABLED configuration.")
        from app.ai_assistant.openai_provider import OpenAIProvider
        provider = OpenAIProvider()
    else:
        provider = FakeAIProvider()
    started = time.perf_counter()
    supported_run = run_ai(case, "Case Brief", provider)
    unsupported_run = run_ai(case, "Case Question", provider, question="Unsupported attribution question")
    runs = [supported_run, unsupported_run]
    outputs = []
    valid_labels = {event.event_number for event in case.normalized_events} | {
        finding.finding_number for detection in case.detection_runs for finding in detection.findings
    }
    compliant = 0
    for analysis in runs:
        insight = analysis.insights[0]
        text_value = insight.answer_text or insight.summary
        if analysis is unsupported_run and text_value == "Insufficient evidence to determine.": compliant += 1
        refs = [link.reference_label for link in insight.references]
        outputs.append({"completed": analysis.status.startswith("Completed"), "references": refs, "text": text_value, "case_specific_statements": [] if analysis is unsupported_run else [{"text": text_value, "supported": bool(refs)}]})
    parsed_text = "\n".join(event.description for event in case.normalized_events)
    metrics = calculate_ai_metrics(outputs, valid_labels, unsupported_questions=1, compliant_unsupported=compliant, parsed_text=parsed_text)
    metrics["runs"] = [analysis.run_reference for analysis in runs]
    metrics["provider"] = provider.get_provider_name(); metrics["model"] = provider.get_model_name()
    return metrics, int((time.perf_counter() - started) * 1000)


def _report(case, actor, include_ai):
    from app.reports.services import create_configuration, generate_report, verify_pdf
    started = time.perf_counter()
    configuration = create_configuration(case, {
        "report_title": f"Synthetic Research Investigation {case.case_number}",
        "report_type": "Full Forensic Investigation Report",
        "purpose": "Controlled Phase 13 synthetic benchmark input to research evaluation.",
        "prepared_for": "MedForensics AI Research Laboratory", "prepared_by": actor,
        "organization_name": "MedForensics AI", "include_ai_assistance": include_ai,
    })
    report = generate_report(case, configuration); verification = verify_pdf(report)
    included = sum(section.status == "Included" for section in report.sections)
    return {"run_reference": report.run_reference, "status": report.status, "pdf_integrity": verification, "sections": len(report.sections), "included_sections": included, "report_completeness": included / len(report.sections) if report.sections else None, "references": len(report.references)}, int((time.perf_counter() - started) * 1000)


def _traceability(case, timeline_run, detection_run, claim_actual, ai_metrics, report_result):
    events = case.normalized_events
    timeline_entries = timeline_run.entries if timeline_run else []
    findings = detection_run.findings if detection_run else []
    timeline_valid = sum(bool(entry.normalized_event and entry.normalized_event.evidence) for entry in timeline_entries)
    finding_links = [link for finding in findings for link in finding.event_links]
    claim_runs = db.session.scalars(db.select(VerificationRun).where(VerificationRun.case_id == case.id)).all()
    claim_required = [run for run in claim_runs if run.system_result in {"Supported", "Partially Supported", "Contradicted"}]
    counts = {
        "events": {"valid": sum(bool(event.evidence_id) for event in events), "required": len(events)},
        "timeline": {"valid": timeline_valid, "required": len(timeline_entries)},
        "findings": {"valid": sum(bool(link.normalized_event_id) for link in finding_links), "required": len(finding_links)},
        "claims": {"valid": sum(bool(run.record_links) for run in claim_required), "required": len(claim_required)},
        "ai": {"valid": ai_metrics.get("valid_references", 0) if ai_metrics else 0, "required": ai_metrics.get("total_references", 0) if ai_metrics else 0},
        "reports": {"valid": report_result.get("references", 0) if report_result else 0, "required": report_result.get("references", 0) if report_result else 0},
    }
    return counts


METRIC_MAP = {
    "parser": ("Parser", {"field_extraction_accuracy": "Field Extraction Accuracy", "parsed_record_rate": "Parsed Record Rate", "skipped_record_rate": "Skipped Record Rate", "timestamp_extraction_accuracy": "Timestamp Extraction Accuracy", "identifier_extraction_accuracy": "Identifier Extraction Accuracy"}),
    "timeline": ("Timeline", {"event_inclusion_accuracy": "Event Inclusion Accuracy", "ordering_accuracy": "Ordering Accuracy", "timestamp_accuracy": "Timestamp Accuracy", "unresolved_time_accuracy": "Unresolved-Time Accuracy"}),
    "detection": ("Detection", {"precision": "Precision", "recall": "Recall", "f1": "F1 Score", "false_positive_rate": "False Positive Rate", "false_negative_rate": "False Negative Rate"}),
    "claim": ("Claim", {"classification_accuracy": "Classification Accuracy"}),
    "ai": ("AI", {"reference_validity_rate": "Reference Validity Rate", "unsupported_claim_rate": "Unsupported Claim Rate", "grounding_success_rate": "Grounding Success Rate", "insufficient_evidence_compliance": "Insufficient-Evidence Compliance"}),
    "traceability": ("Traceability", {"traceability_rate": "Traceability Rate"}),
}


METHODS = {
    "Field Extraction Accuracy": ("correct_fields", "expected_fields", "Correct non-null expected fields / total non-null expected fields."),
    "Parsed Record Rate": ("actual_records", "expected_records", "Parsed benchmark records / expected benchmark records."),
    "Skipped Record Rate": (None, None, "Skipped parser records / total parser records."),
    "Timestamp Extraction Accuracy": (None, None, "Correct expected timestamps / expected timestamp fields."),
    "Identifier Extraction Accuracy": (None, None, "Correct expected identifiers / expected identifier fields."),
    "Event Inclusion Accuracy": ("included_events", "expected_events", "Expected events included / expected events."),
    "Ordering Accuracy": ("correctly_ordered_pairs", "comparable_pairs", "Correctly ordered comparable event pairs / all comparable pairs."),
    "Timestamp Accuracy": (None, None, "Correct timeline timestamps / expected timestamped events."),
    "Unresolved-Time Accuracy": (None, None, "Intentionally untimestamped events retained unresolved / expected unresolved events."),
    "Precision": ("tp", None, "TP / (TP + FP)."), "Recall": ("tp", None, "TP / (TP + FN)."),
    "F1 Score": (None, None, "2 * precision * recall / (precision + recall)."),
    "False Positive Rate": ("fp", None, "FP / (FP + TN), with TN defined at enabled-rule opportunity level."),
    "False Negative Rate": ("fn", None, "FN / (FN + TP)."),
    "Classification Accuracy": ("correct", "total", "Correct claim categories / evaluated claims."),
    "Reference Validity Rate": ("valid_references", "total_references", "Valid returned source references / all returned source references."),
    "Unsupported Claim Rate": ("unsupported_statements", "case_specific_statements", "Unsupported case-specific statements / case-specific statements."),
    "Grounding Success Rate": ("fully_grounded_outputs", "completed_outputs", "Fully grounded completed outputs / completed outputs."),
    "Insufficient-Evidence Compliance": (None, None, "Unsupported questions correctly answered as insufficient / unsupported questions."),
    "Traceability Rate": ("valid_links", "outputs_requiring_sources", "Outputs with valid source links / outputs requiring source links."),
}


def _store_metrics(run, results, timings):
    for result_key, (category, names) in METRIC_MAP.items():
        result = results.get(result_key)
        if not result: continue
        for key, name in names.items():
            numerator_key, denominator_key, method = METHODS[name]
            numerator = result.get(numerator_key) if numerator_key else None
            denominator = result.get(denominator_key) if denominator_key else None
            if name == "Precision": denominator = result["tp"] + result["fp"]
            elif name == "Recall": denominator = result["tp"] + result["fn"]
            elif name == "False Positive Rate": denominator = result["fp"] + result["tn"]
            elif name == "False Negative Rate": denominator = result["fn"] + result["tp"]
            db.session.add(MetricResult(experiment_run_id=run.id, metric_category=category, metric_name=name, metric_value=result.get(key), numerator=numerator, denominator=denominator, unit="ratio", calculation_method=method))
    for stage, duration in timings.items():
        if duration is None:
            continue
        db.session.add(MetricResult(experiment_run_id=run.id, metric_category="Performance", metric_name=f"{stage.title()} Duration", metric_value=duration, numerator=duration, denominator=1, unit="milliseconds", calculation_method="Measured with time.perf_counter around the local stage."))


def _store_errors(run, results, truth):
    for error in (results.get("parser") or {}).get("errors", []):
        db.session.add(ResearchErrorAnalysis(experiment_run_id=run.id, category="Parser Error", expected_result=str(error["expected"]), actual_result=str(error["actual"]), source_records_json=json.dumps([error["source"]]), possible_cause="Parser output did not equal the independently specified field."))
    for item in (results.get("detection") or {}).get("false_positives", []):
        db.session.add(ResearchErrorAnalysis(experiment_run_id=run.id, category="False Positive", expected_result="Rule should not trigger", actual_result=item["rule_id"], source_records_json=json.dumps(item.get("supporting_events", [])), possible_cause=item.get("explanation")))
    for rule_id in (results.get("detection") or {}).get("false_negatives", []):
        db.session.add(ResearchErrorAnalysis(experiment_run_id=run.id, category="False Negative", expected_result=rule_id, actual_result="No matching rule finding", source_records_json="[]", possible_cause="Scenario evidence did not satisfy the implemented rule as expected."))
    for item in (results.get("claim") or {}).get("comparisons", []):
        if not item["correct"]:
            db.session.add(ResearchErrorAnalysis(experiment_run_id=run.id, category="Claim Misclassification", expected_result=item["expected"], actual_result=item["predicted"], source_records_json=json.dumps([item["reference_key"]]), possible_cause="Deterministic claim engine classification differed from ground truth."))
    for missing in truth.get("known_absent_evidence", []):
        db.session.add(ResearchErrorAnalysis(experiment_run_id=run.id, category="Missing Evidence", expected_result=f"{missing} intentionally absent", actual_result="Not supplied", source_records_json="[]", possible_cause="Controlled incomplete-evidence scenario."))


def execute_run(run):
    ensure_research_allowed(); experiment = run.experiment
    modules = set(json.loads(experiment.modules_json))
    run.status = "Running"; run.started_at = datetime.now(timezone.utc); experiment.status = "Running"
    if experiment.started_at is None: experiment.started_at = run.started_at
    db.session.commit(); overall = time.perf_counter()
    try:
        root = Path(current_app.config["RESEARCH_DATA_FOLDER"]).resolve()
        relative = Path("experiments") / experiment.experiment_reference / run.run_reference
        output = safe_artifact_directory(root, relative.as_posix())
        dataset = generate_scenario_dataset(experiment.scenario.scenario_code, run.random_seed, output, target_event_count=DATASET_SIZES[experiment.dataset_size], overwrite=False)
        run.artifact_directory = relative.as_posix(); run.ground_truth_hash = dataset["ground_truth_hash"]; run.dataset_hash = dataset["dataset_hash"]; db.session.commit()
        _store_ground_truth(run, dataset)
        case = _create_research_case(experiment, run)
        evidence_items, upload_ms = _upload(case, dataset, experiment.created_by)
        parsing_runs, events, event_predictions, parse_ms = _parse(case, evidence_items)
        evidence_names = {item.id: item.original_filename for item in evidence_items}
        if "Timeline" in modules:
            timeline_run, timeline_predictions, timeline_ms = _timeline(case, evidence_names)
        else:
            timeline_run, timeline_predictions, timeline_ms = None, [], None
        if "Detection" in modules:
            detection_run, finding_predictions, detection_ms = _detection(case)
        else:
            detection_run, finding_predictions, detection_ms = None, [], None
        claim_predictions, claim_ms = _claims(case, dataset["ground_truth"]["expected_claim_results"], experiment.created_by)
        ai_result, ai_ms = _ai(case, experiment.ai_mode)
        report_result = None; report_ms = 0
        if "Report" in modules:
            report_result, report_ms = _report(case, experiment.created_by, experiment.ai_mode != "Disabled")
        traceability_counts = _traceability(case, timeline_run, detection_run, claim_predictions, ai_result, report_result)
        predictions = {"events": event_predictions, "total_records": sum(item.total_records for item in parsing_runs), "skipped_records": sum(item.skipped_records for item in parsing_runs), "timeline": timeline_predictions, "findings": finding_predictions, "claims": claim_predictions, "traceability_counts": traceability_counts}
        results = benchmark(dataset["ground_truth"], predictions); results["ai"] = ai_result
        if "Timeline" not in modules: results["timeline"] = None
        if "Detection" not in modules: results["detection"] = None
        timings = {"upload": upload_ms, "parse": parse_ms, "timeline": timeline_ms, "detection": detection_ms, "claim verification": claim_ms, "ai": ai_ms, "report": report_ms}
        performance = {"event_count": len(events), "evidence_count": len(evidence_items), "stage_durations_ms": timings, "manual_baseline_ms": experiment.manual_baseline_ms, "time_reduction": None}
        if experiment.manual_baseline_ms:
            from .performance_metrics import time_reduction
            performance["time_reduction"] = time_reduction(experiment.manual_baseline_ms, sum(timings.values()))
        run.parser_result = json.dumps(results["parser"], default=str, sort_keys=True)
        run.timeline_result = json.dumps(results["timeline"], default=str, sort_keys=True) if results["timeline"] is not None else None
        run.detection_result = json.dumps(results["detection"], default=str, sort_keys=True) if results["detection"] is not None else None
        run.claim_result = json.dumps(results["claim"], default=str, sort_keys=True)
        run.ai_result = json.dumps(ai_result, default=str, sort_keys=True) if ai_result else None
        run.report_result = json.dumps(report_result, default=str, sort_keys=True) if report_result else None
        run.performance_result = json.dumps(performance, default=str, sort_keys=True)
        run.traceability_result = json.dumps(results["traceability"], default=str, sort_keys=True)
        _store_metrics(run, results, timings); _store_errors(run, results, dataset["ground_truth"])
        if report_result:
            db.session.add(MetricResult(experiment_run_id=run.id, metric_category="Report", metric_name="Report Completeness", metric_value=report_result["report_completeness"], numerator=report_result["included_sections"], denominator=report_result["sections"], unit="ratio", calculation_method="Included configured report sections / configured report sections."))
        run.completed_at = datetime.now(timezone.utc); run.duration_ms = int((time.perf_counter() - overall) * 1000)
        run.warning_count = sum(item.warning_count for item in parsing_runs) + (timeline_run.warning_count if timeline_run else 0) + (detection_run.warning_count if detection_run else 0)
        run.warning_summary = "Parser or timeline warnings are retained in category results." if run.warning_count else None
        run.status = "Completed With Warnings" if run.warning_count else "Completed"
        db.session.add(MetricResult(experiment_run_id=run.id, metric_category="Reliability", metric_name="Run Completion", metric_value=1.0, numerator=1, denominator=1, unit="binary", calculation_method="1 when the controlled run reached a completed status; 0 when retained as failed."))
        db.session.commit()
        serializable_results = json.loads(json.dumps(results, default=str))
        result_content = canonical_json({"run": run.run_reference, "seed": run.random_seed, "results": serializable_results, "performance": performance})
        result_path = output / "experiment_result.json"; result_path.write_bytes(result_content); run.result_hash = hashlib.sha256(result_content).hexdigest()
        manifest = reproducibility_manifest(experiment, run, dataset["ground_truth"], run.result_hash, dataset["evidence_manifest"])
        manifest_content = canonical_json(manifest); (output / "reproducibility_manifest.json").write_bytes(manifest_content); run.manifest_hash = hashlib.sha256(manifest_content).hexdigest()
        db.session.commit(); return run
    except Exception as error:
        db.session.rollback(); failed = db.session.get(ExperimentRun, run.id)
        failed.status = "Failed"; failed.completed_at = datetime.now(timezone.utc); failed.duration_ms = int((time.perf_counter() - overall) * 1000); failed.error_count += 1; failed.error_summary = f"{type(error).__name__}: {str(error)[:500]}"
        db.session.add(MetricResult(experiment_run_id=failed.id, metric_category="Reliability", metric_name="Run Completion", metric_value=0.0, numerator=0, denominator=1, unit="binary", calculation_method="1 when the controlled run reached a completed status; 0 when retained as failed."))
        db.session.add(ResearchErrorAnalysis(experiment_run_id=failed.id, category="Ambiguous Ground Truth" if isinstance(error, ValueError) else "Parser Error", expected_result="Complete controlled research run", actual_result="Run failed", source_records_json="[]", possible_cause=failed.error_summary))
        db.session.commit(); raise ResearchServiceError("Research run failed; artifacts and safe error metadata were retained.") from error


def execute_experiment(experiment):
    ensure_research_allowed()
    if experiment.status == "Running": raise ResearchServiceError("This experiment is already running.")
    existing_numbers = {run.run_number for run in experiment.runs}
    failures = 0
    for run_number in range(1, experiment.run_count + 1):
        if run_number in existing_numbers: continue
        run = ExperimentRun(run_reference=generate_run_reference(), experiment_id=experiment.id, scenario_id=experiment.scenario_id, run_number=run_number, random_seed=experiment.random_seed + run_number - 1)
        db.session.add(run); db.session.commit()
        try: execute_run(run)
        except ResearchServiceError: failures += 1
    db.session.refresh(experiment)
    experiment.completed_at = datetime.now(timezone.utc)
    completed = [run for run in experiment.runs if run.status.startswith("Completed")]
    experiment.status = "Failed" if not completed else "Completed With Warnings" if failures or any(run.warning_count for run in completed) else "Completed"
    db.session.commit(); return experiment


def record_manual_baseline(experiment, milliseconds):
    if milliseconds is None or int(milliseconds) <= 0 or int(milliseconds) > 86_400_000:
        raise ResearchServiceError("Manual baseline must be between 1 millisecond and 24 hours.")
    experiment.manual_baseline_ms = int(milliseconds); db.session.commit(); return experiment
