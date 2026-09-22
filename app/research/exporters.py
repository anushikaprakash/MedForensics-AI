"""Secret-free research exports, publication tables, manifests, and reports."""

import csv
import hashlib
import html
import io
import json
import platform
from pathlib import Path

from app.version import APP_VERSION
from .constants import RESEARCH_FRAMEWORK_VERSION
from .ground_truth import canonical_json


def _json(value, default):
    try:
        return json.loads(value) if value else default
    except (TypeError, json.JSONDecodeError):
        return default


def experiment_payload(experiment):
    return {
        "experiment_reference": experiment.experiment_reference,
        "name": experiment.name,
        "description": experiment.description,
        "experiment_type": experiment.experiment_type,
        "scenario_id": experiment.scenario.scenario_code,
        "seed": experiment.random_seed,
        "run_count": experiment.run_count,
        "dataset_size": experiment.dataset_size,
        "ai_mode": experiment.ai_mode,
        "replay_mode": experiment.replay_mode,
        "modules": _json(experiment.modules_json, []),
        "status": experiment.status,
        "application_version": experiment.application_version,
        "created_by": experiment.created_by,
        "created_at": experiment.created_at.isoformat(),
        "runs": [run_payload(run) for run in experiment.runs],
    }


def run_payload(run):
    return {
        "run_reference": run.run_reference,
        "run_number": run.run_number,
        "seed": run.random_seed,
        "status": run.status,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "duration_ms": run.duration_ms,
        "results": {
            "parser": _json(run.parser_result, None),
            "timeline": _json(run.timeline_result, None),
            "detection": _json(run.detection_result, None),
            "claim": _json(run.claim_result, None),
            "ai": _json(run.ai_result, None),
            "report": _json(run.report_result, None),
            "performance": _json(run.performance_result, None),
            "traceability": _json(run.traceability_result, None),
        },
        "metrics": [{
            "category": metric.metric_category, "name": metric.metric_name,
            "value": metric.metric_value, "numerator": metric.numerator,
            "denominator": metric.denominator, "unit": metric.unit,
            "method": metric.calculation_method, "notes": metric.notes,
        } for metric in run.metrics],
        "errors": [{
            "category": error.category, "expected": error.expected_result,
            "actual": error.actual_result,
            "source_records": _json(error.source_records_json, []),
            "possible_cause": error.possible_cause, "researcher_note": error.researcher_note,
        } for error in run.errors],
        "warnings": run.warning_count,
        "warning_summary": run.warning_summary,
        "errors_count": run.error_count,
        "error_summary": run.error_summary,
        "integrity": {
            "label": "Research Artifact Integrity Hash",
            "ground_truth_sha256": run.ground_truth_hash,
            "dataset_sha256": run.dataset_hash,
            "result_sha256": run.result_hash,
            "manifest_sha256": run.manifest_hash,
        },
    }


def csv_export(experiment):
    stream = io.StringIO(newline="")
    fields = ["application_version", "experiment_reference", "scenario_id", "run_reference", "seed", "status", "category", "metric", "value", "numerator", "denominator", "unit", "calculation_method"]
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    def neutralize(value):
        text_value = "" if value is None else str(value)
        return "'" + text_value if text_value.startswith(("=", "+", "-", "@", "\t", "\r")) else text_value
    for run in experiment.runs:
        for metric in run.metrics:
            writer.writerow({
                "application_version": neutralize(experiment.application_version),
                "experiment_reference": neutralize(experiment.experiment_reference),
                "scenario_id": neutralize(experiment.scenario.scenario_code),
                "run_reference": neutralize(run.run_reference), "seed": run.random_seed,
                "status": neutralize(run.status), "category": neutralize(metric.metric_category),
                "metric": neutralize(metric.metric_name), "value": metric.metric_value,
                "numerator": metric.numerator, "denominator": metric.denominator,
                "unit": neutralize(metric.unit), "calculation_method": neutralize(metric.calculation_method),
            })
    return stream.getvalue()


def reproducibility_manifest(experiment, run, ground_truth, result_hash, evidence_manifest):
    from app.ai_assistant.prompts import PROMPT_VERSIONS
    from app.detection.registry import enabled_rules
    return {
        "application_version": APP_VERSION,
        "research_framework_version": RESEARCH_FRAMEWORK_VERSION,
        "python_version": platform.python_version(),
        "scenario_id": experiment.scenario.scenario_code,
        "scenario_version": experiment.scenario.ground_truth_version,
        "seed": run.random_seed,
        "dataset_size": len(ground_truth["expected_events"]),
        "rule_versions": {rule.rule_id: rule.version for rule in enabled_rules()},
        "parser_versions": {"csv": "1.0", "json": "1.0", "log": "1.0", "text": "1.0"},
        "ai_mode": experiment.ai_mode,
        "ai_model": "fake-deterministic-model" if experiment.ai_mode == "Fake Provider" else None,
        "prompt_versions": PROMPT_VERSIONS if experiment.ai_mode != "Disabled" else {},
        "configuration": {
            "experiment_type": experiment.experiment_type,
            "dataset_size": experiment.dataset_size,
            "replay_mode": experiment.replay_mode,
            "modules": _json(experiment.modules_json, []),
        },
        "start_time": run.started_at.isoformat() if run.started_at else None,
        "end_time": run.completed_at.isoformat() if run.completed_at else None,
        "ground_truth_hash": run.ground_truth_hash,
        "synthetic_dataset_hash": run.dataset_hash,
        "result_hash": result_hash,
        "evidence_bundle_manifest": evidence_manifest,
        "integrity_label": "Research Artifact Integrity Hash",
    }


def publication_tables(experiment):
    rows = []
    for run in experiment.runs:
        metrics = {(item.metric_category, item.metric_name): item.metric_value for item in run.metrics}
        rows.append({
            "run": run.run_reference, "seed": run.random_seed,
            "parser_accuracy": metrics.get(("Parser", "Field Extraction Accuracy")),
            "timeline_accuracy": metrics.get(("Timeline", "Ordering Accuracy")),
            "detection_precision": metrics.get(("Detection", "Precision")),
            "detection_recall": metrics.get(("Detection", "Recall")),
            "detection_f1": metrics.get(("Detection", "F1 Score")),
            "claim_accuracy": metrics.get(("Claim", "Classification Accuracy")),
            "duration_ms": run.duration_ms,
        })
    return rows


def research_report_html(experiment):
    payload = experiment_payload(experiment)
    rows = publication_tables(experiment)
    metric_rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(value)) if value is not None else 'Not Yet Measured'}</td>" for value in row.values()) + "</tr>"
        for row in rows
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>MedForensics AI Experimental Evaluation Report</title>
<style>body{{font:15px Arial,sans-serif;color:#12233a;max-width:1000px;margin:40px auto;line-height:1.5}}h1,h2{{color:#073a5b}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #b9c8d4;padding:8px;text-align:left}}th{{background:#eaf4f8}}.notice{{padding:12px;background:#fff4ce;border-left:4px solid #d99a00}}</style></head><body>
<h1>MedForensics AI Experimental Evaluation Report</h1><p class="notice">Synthetic research results only. No real hospital, patient, device, clinical, regulatory, or operational validation is claimed.</p>
<h2>Experiment objective</h2><p>{html.escape(experiment.description or experiment.name)}</p>
<h2>Scenario and methodology</h2><p>{html.escape(experiment.scenario.scenario_code)} - {html.escape(experiment.scenario.name)}. Seed {experiment.random_seed}; application v{html.escape(experiment.application_version)}. Ground truth was defined before pipeline predictions.</p>
<h2>Measured results</h2><table><thead><tr><th>Run</th><th>Seed</th><th>Parser accuracy</th><th>Timeline ordering</th><th>Detection precision</th><th>Detection recall</th><th>Detection F1</th><th>Claim accuracy</th><th>Duration ms</th></tr></thead><tbody>{metric_rows}</tbody></table>
<h2>Error analysis</h2><p>{sum(len(run.errors) for run in experiment.runs)} retained error-analysis record(s). See JSON export for source-level detail.</p>
<h2>Reproducibility</h2><p>Each completed run stores scenario, seed, versions, configuration, raw metrics, and SHA-256 research-artifact integrity hashes.</p>
<h2>Limitations</h2><p>Results apply only to deterministic synthetic data and the tested local software version. They do not establish clinical effectiveness, production security, regulatory compliance, or real-world hospital performance.</p>
<script type="application/json" id="research-data">{html.escape(json.dumps(payload, ensure_ascii=False))}</script></body></html>"""


def research_report_pdf(experiment, destination: Path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(destination), pagesize=A4, leftMargin=18*mm, rightMargin=18*mm, topMargin=18*mm, bottomMargin=18*mm, title="MedForensics AI Experimental Evaluation Report")
    story = [Paragraph("MedForensics AI Experimental Evaluation Report", styles["Title"]), Spacer(1, 8), Paragraph("Synthetic research results only. No real-world hospital, clinical, regulatory, or operational validation is claimed.", styles["Italic"]), Spacer(1, 14)]
    story += [Paragraph("Experiment", styles["Heading2"]), Paragraph(f"{experiment.experiment_reference}: {html.escape(experiment.name)}", styles["BodyText"]), Paragraph(f"Scenario: {experiment.scenario.scenario_code} - {html.escape(experiment.scenario.name)} | Seed: {experiment.random_seed} | Application: v{experiment.application_version}", styles["BodyText"]), Spacer(1, 10)]
    data = [["Run", "Seed", "Parser", "Timeline", "Precision", "Recall", "F1", "Claim", "ms"]]
    ratio_keys = ("parser_accuracy", "timeline_accuracy", "detection_precision", "detection_recall", "detection_f1", "claim_accuracy")
    for row in publication_tables(experiment):
        ratios = [f"{row[key] * 100:.1f}%" if row[key] is not None else "N/M" for key in ratio_keys]
        data.append([row["run"], str(row["seed"]), *ratios, str(row["duration_ms"]) if row["duration_ms"] is not None else "N/M"])
    table = Table(data, repeatRows=1, colWidths=[31*mm, 10*mm, 17*mm, 17*mm, 17*mm, 17*mm, 14*mm, 16*mm, 13*mm])
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#0b496b")), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("GRID", (0,0), (-1,-1), .4, colors.HexColor("#9eb3bf")), ("FONTSIZE", (0,0), (-1,-1), 7), ("VALIGN", (0,0), (-1,-1), "TOP"), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#edf5f8")])]))
    story += [Paragraph("Measured Results", styles["Heading2"]), table, Spacer(1, 12), Paragraph("Methodology", styles["Heading2"]), Paragraph("Ground truth was defined independently before predictions. Undefined metrics remain unreported when denominators are zero.", styles["BodyText"]), Paragraph("Limitations", styles["Heading2"]), Paragraph("These measurements apply only to the included synthetic datasets and local execution environment. External validity requires independent real-world evaluation under appropriate governance.", styles["BodyText"])]
    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#607789"))
        canvas.drawString(18*mm, 10*mm, "MedForensics AI - Synthetic research evaluation only")
        canvas.drawRightString(A4[0] - 18*mm, 10*mm, f"Page {document.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return hashlib.sha256(destination.read_bytes()).hexdigest()
