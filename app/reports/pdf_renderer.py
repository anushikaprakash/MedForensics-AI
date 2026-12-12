"""Standalone, evidence-backed PDF renderer for final forensic reports."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import json

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY = colors.HexColor("#123A63")
STEEL = colors.HexColor("#5D7896")
PALE = colors.HexColor("#EAF3FA")
CYAN = colors.HexColor("#16BDEB")
GREEN = colors.HexColor("#1A9B78")
RED = colors.HexColor("#C8505A")
GOLD = colors.HexColor("#D49A2A")


def _safe(value):
    return (str(value if value not in (None, "") else "Not recorded")
            .replace("—", "-").replace("–", "-").replace("‑", "-")
            .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _text(value, limit=900):
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=True, default=str)
    rendered = str(value if value not in (None, "") else "Not recorded")
    return rendered if len(rendered) <= limit else rendered[:limit] + " ..."


def _p(value, style):
    return Paragraph(_safe(_text(value)), style)


def _table(rows, widths, styles, *, header=True):
    cooked = [[_p(value, styles["PdfSmall"]) for value in row] for row in rows]
    table = Table(cooked, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B5C6D5")),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, colors.HexColor("#F5F9FC")]),
    ]
    if header:
        commands += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    table.setStyle(TableStyle(commands))
    return table


def _kv(items, styles):
    return _table([["Field", "Value"], *[[label, value] for label, value in items]], [48 * mm, 119 * mm], styles)


def _section(story, number, title, styles):
    story.extend([Spacer(1, 3 * mm), Paragraph(f"{number}. {title}", styles["PdfSection"]), Spacer(1, 2 * mm)])


def _flatten_tool_record(value, prefix="record"):
    """Expand persisted JSON so every stored tool-result value reaches the PDF."""
    rows = []
    if isinstance(value, dict):
        if not value: return [(prefix, "{}")]
        for key, child in value.items():
            rows.extend(_flatten_tool_record(child, f"{prefix}.{key}"))
    elif isinstance(value, list):
        if not value: return [(prefix, "[]")]
        for index, child in enumerate(value):
            rows.extend(_flatten_tool_record(child, f"{prefix}[{index}]"))
    else:
        rendered = str(value if value is not None else "null")
        chunks = [rendered[index:index + 800] for index in range(0, len(rendered), 800)] or [""]
        rows.extend((prefix if index == 0 else f"{prefix} (continued)", chunk)
                    for index, chunk in enumerate(chunks))
    return rows


def _tool_run_story(story, run, styles):
    story.append(Paragraph(f"Persisted run {_safe(run.get('reference'))}", styles["PdfSubsection"]))
    story.append(_kv([
        ("Status", run.get("status")), ("Actual execution", run.get("actual_execution")),
        ("Selected operation", run.get("operation")),
        ("Source evidence", f"{run.get('evidence')} / {run.get('evidence_filename')} / {run.get('evidence_type')}"),
        ("Input SHA-256", run.get("input_sha256")), ("Post-run SHA-256", run.get("post_run_sha256")),
        ("Input integrity", run.get("integrity")), ("Operator", run.get("operator")),
        ("Started", run.get("started")), ("Completed", run.get("completed")),
        ("Captured record count", run.get("result_count")), ("Run summary", run.get("summary")),
        ("Error", run.get("error")),
    ], styles))
    interpretation = run.get("interpretation") or {}
    story.append(Paragraph("Evidence-grounded interpretation", styles["PdfSubsection"]))
    story.append(_kv([
        ("Relevant observations", interpretation.get("relevant_observations")),
        ("Timeline relationship", interpretation.get("relationship_to_timeline")),
        ("MFAI relationship", interpretation.get("relationship_to_mfai")),
        ("Deterministic findings", interpretation.get("relationship_to_deterministic_findings")),
        ("Potential significance", interpretation.get("potential_evidentiary_significance")),
        ("Limitations", interpretation.get("limitations")),
        ("Human review required", interpretation.get("human_review_required")),
    ], styles))
    records = run.get("structured_results") or []
    story.append(Paragraph("Complete persisted captured records", styles["PdfSubsection"]))
    if records:
        for index, record in enumerate(records, 1):
            story.append(Paragraph(f"Captured record {index} of {len(records)}", styles["PdfSmall"]))
            story.append(_table([["Stored field", "Stored value"], *_flatten_tool_record(record)],
                                [55*mm, 112*mm], styles))
    else:
        story.append(Paragraph("This completed execution persisted zero captured matches or normalized records.", styles["PdfNote"]))
    artifacts = run.get("artifacts") or []
    story.append(Paragraph("Derived artifacts", styles["PdfSubsection"]))
    if artifacts:
        story.append(_table([["Artifact", "Type / media", "Size", "SHA-256"],
                             *[[item.get("reference"), f"{item.get('type')} / {item.get('media_type')}",
                                item.get("size"), item.get("sha256")] for item in artifacts]],
                            [32*mm, 48*mm, 20*mm, 67*mm], styles))
    else:
        story.append(Paragraph("No derived artifact is persisted for this run.", styles["PdfNote"]))
    custody = run.get("custody") or []
    story.append(Paragraph("Tool-run custody history", styles["PdfSubsection"]))
    if custody:
        story.append(_table([["Action", "Actor", "Timestamp", "Detail"],
                             *[[item.get("action"), item.get("actor"), item.get("timestamp"), item.get("detail")]
                               for item in custody]], [40*mm, 28*mm, 40*mm, 59*mm], styles))
    else:
        story.append(Paragraph("No tool-run custody events are persisted.", styles["PdfNote"]))


def _parse_time(value):
    if not value or value == "Not recorded": return None
    try: return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError): return None


def _activity_chart(events, styles):
    parsed = [item for item in (_parse_time(row.get("timestamp")) for row in events) if item]
    if not parsed: return Paragraph("No resolved event timestamps are available for this graph.", styles["BodyText"])
    buckets = Counter(item.strftime("%m-%d %H:%M") for item in parsed)
    labels = list(buckets)[-12:]; values = [buckets[label] for label in labels]
    drawing = Drawing(470, 185); chart = HorizontalLineChart()
    chart.x, chart.y, chart.width, chart.height = 45, 40, 400, 110; chart.data = [values]
    chart.categoryAxis.categoryNames = labels; chart.categoryAxis.labels.angle = 35; chart.categoryAxis.labels.fontSize = 6
    chart.valueAxis.valueMin = 0; chart.valueAxis.valueMax = max(values) + 1; chart.valueAxis.valueStep = max(1, (max(values) + 1) // 4)
    chart.lines[0].strokeColor = CYAN; chart.lines[0].strokeWidth = 2; drawing.add(chart)
    drawing.add(String(235, 4, "Event time (source-normalized)", textAnchor="middle", fontSize=7, fillColor=STEEL)); drawing.add(String(5, 95, "Count", fontSize=7, fillColor=STEEL))
    return drawing


def _mfai_chart(mfai, styles):
    candidates = [item.get("mfai", {}) for item in mfai if isinstance(item, dict) and item.get("mfai")]
    scores = candidates[-1].get("class_scores", {}) if candidates else {}
    if not scores: return Paragraph("No persisted seven-class score vector is available.", styles["BodyText"])
    labels = list(scores); values = [float(scores[label]) * 100 for label in labels]
    drawing = Drawing(470, 205); chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 45, 55, 400, 120; chart.data = [values]
    chart.categoryAxis.categoryNames = labels; chart.categoryAxis.labels.angle = 35; chart.categoryAxis.labels.fontSize = 6
    chart.valueAxis.valueMin = 0; chart.valueAxis.valueMax = max(100, max(values) + 5); chart.valueAxis.valueStep = 20
    chart.bars[0].fillColor = CYAN; chart.bars[0].strokeColor = NAVY; drawing.add(chart)
    drawing.add(String(5, 115, "Score %", fontSize=7, fillColor=STEEL)); return drawing


def _evidence_group(item):
    value = f"{item.get('type', '')} {item.get('format', '')} {item.get('mime', '')}".lower()
    if any(term in value for term in ("log", "json", "csv", "xml")): return "Structured Logs"
    if any(term in value for term in ("pcap", "capture")): return "Network Capture"
    if any(term in value for term in ("memory", ".mem", "vmem", "dmp")): return "Memory"
    if any(term in value for term in ("disk image", "logical", ".img", ".dd", "e01")): return "Disk/Logical Image"
    if any(term in value for term in ("suspicious", "executable", "script", "malware")): return "Suspicious Files"
    if any(term in value for term in ("metadata", "image", "document", "pdf", "jpeg", "png")): return "Metadata Evidence"
    return "General Files"


def _evidence_chart(evidence, styles):
    counts = Counter(_evidence_group(item) for item in evidence)
    if not counts: return Paragraph("No persisted evidence is available for this graph.", styles["BodyText"])
    drawing = Drawing(470, 190); pie = Pie(); pie.x, pie.y, pie.width, pie.height = 25, 20, 145, 145
    pie.data = list(counts.values()); pie.labels = [f"{name}: {count}" for name, count in counts.items()]
    palette = [CYAN, NAVY, GREEN, GOLD, RED, colors.HexColor("#7E6BB7"), STEEL]
    for index in range(len(pie.data)):
        pie.slices[index].fillColor = palette[index % len(palette)]; pie.slices[index].fontSize = 7
    drawing.add(pie); return drawing


def _tool_chart(tools, styles):
    if not tools: return Paragraph("No forensic tool readiness records are available.", styles["BodyText"])
    order = ["Failed", "No Compatible Evidence", "Ready", "Desktop Review", "Completed"]
    values = [order.index(item.get("status")) + 1 if item.get("status") in order else 0 for item in tools]
    drawing = Drawing(470, 190); chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 45, 45, 400, 115; chart.data = [values]
    chart.categoryAxis.categoryNames = [item.get("tool") for item in tools]; chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0; chart.valueAxis.valueMax = 5; chart.valueAxis.valueStep = 1
    chart.bars[0].fillColor = GREEN; chart.bars[0].strokeColor = NAVY; drawing.add(chart)
    drawing.add(String(45, 12, "Status scale: 1 Failed | 2 No compatible evidence | 3 Ready | 4 Desktop review | 5 Completed", fontSize=6, fillColor=STEEL)); return drawing


def _finding_chart(findings, styles):
    """Render a severity graph only when the case has enough real findings."""
    if len(findings) < 2:
        return Paragraph("A findings-by-severity graph was not produced because fewer than two real findings are persisted.", styles["PdfNote"])
    order = ["Critical", "High", "Medium", "Low", "Informational"]
    counts = Counter(str(item.get("severity") or "Informational").title() for item in findings)
    labels = [label for label in order if counts.get(label)]
    values = [counts[label] for label in labels]
    drawing = Drawing(470, 185); chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 45, 45, 400, 110; chart.data = [values]
    chart.categoryAxis.categoryNames = labels; chart.categoryAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0; chart.valueAxis.valueMax = max(values) + 1
    chart.valueAxis.valueStep = 1; chart.bars[0].fillColor = RED; chart.bars[0].strokeColor = NAVY
    drawing.add(chart); drawing.add(String(5, 100, "Count", fontSize=7, fillColor=STEEL)); return drawing


def render(report, path, *, context=None, generated_at=None):
    """Render a valid standalone PDF. Final PDF hash is persisted after rendering."""
    context = context or {}; meta = report["report"]; case = context.get("case") or report["case"]
    incident = context.get("incident") or {}; evidence = context.get("evidence", []); events = context.get("events", [])
    timeline = context.get("timeline", []); findings = context.get("findings", []); mfai = context.get("mfai", [])
    tools = context.get("tool_analysis", []); acquisitions = context.get("acquisitions", []); metadata = context.get("metadata_evidence", []); notes = context.get("notes", []); sequences = context.get("mfai_sequences", [])
    generated = generated_at or datetime.now().astimezone().isoformat()
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="PdfCover", parent=styles["Title"], fontSize=25, leading=31, textColor=NAVY, alignment=TA_CENTER, spaceAfter=8))
    styles.add(ParagraphStyle(name="PdfSubtitle", parent=styles["Heading1"], fontSize=15, leading=19, textColor=STEEL, alignment=TA_CENTER))
    styles.add(ParagraphStyle(name="PdfSection", parent=styles["Heading1"], fontSize=15, leading=19, textColor=NAVY, spaceBefore=7, spaceAfter=5))
    styles.add(ParagraphStyle(name="PdfSubsection", parent=styles["Heading2"], fontSize=11, leading=14, textColor=NAVY, spaceBefore=5, spaceAfter=3))
    styles.add(ParagraphStyle(name="PdfSmall", parent=styles["BodyText"], fontSize=7, leading=9, textColor=colors.HexColor("#24384A")))
    styles.add(ParagraphStyle(name="PdfNote", parent=styles["BodyText"], fontSize=8, leading=11, textColor=STEEL, backColor=PALE, borderPadding=6, spaceBefore=3, spaceAfter=5))
    story = [Spacer(1, 34*mm), Paragraph("MEDFORENSICS AI", styles["PdfCover"]), Paragraph("DIGITAL FORENSIC INVESTIGATION REPORT", styles["PdfSubtitle"]), Spacer(1, 16*mm), Paragraph(_safe(meta.get("title")), styles["PdfCover"]), Spacer(1, 9*mm)]
    story.append(_kv([("Report ID", meta.get("reference")), ("Investigation ID", case.get("investigation_id")), ("Case ID", case.get("number")), ("Incident ID", incident.get("number")), ("Version", meta.get("version")), ("Prepared by", meta.get("prepared_by")), ("Generated at", generated)], styles))
    story.extend([Spacer(1, 14*mm), Paragraph("CONFIDENTIAL - AUTHORIZED INVESTIGATION USE", styles["PdfSubtitle"]), Paragraph(_safe(meta.get("disclaimer")), styles["PdfNote"]), PageBreak()])

    _section(story, 1, "EXECUTIVE SUMMARY", styles)
    story.append(_kv([("Investigation ID", case.get("investigation_id")), ("Case ID", case.get("number")), ("Incident ID", incident.get("number")), ("Target application", case.get("target_application")), ("Target URL", case.get("target_url")), ("Investigation status", case.get("status")), ("Severity", incident.get("severity") or case.get("priority")), ("Investigator", case.get("investigator")), ("Authorization", "Confirmed" if case.get("authorization_confirmed") else "Not recorded"), ("Authorized by", case.get("authorization_confirmed_by")), ("Authorization time", case.get("authorization_confirmed_at")), ("Collection method", (context.get("connected_investigation") or {}).get("collection_method")), ("Start time", case.get("created")), ("Report time", generated), ("Overall assessment", context.get("connected_assessment") or case.get("description"))], styles))
    if case.get("target_url") == "http://127.0.0.1:3000":
        story.append(Paragraph("OWASP Juice Shop was used as an independent authorized external validation application to assess MedForensics behavior on previously unseen application activity.", styles["PdfNote"]))
    _section(story, 2, "INCIDENT DETAILS", styles)
    representative_mfai = next((item.get("mfai", {}) for item in reversed(mfai) if isinstance(item, dict) and item.get("mfai")), {})
    story.append(_kv([("Incident type", case.get("incident_type")), ("Incident source", case.get("target_application") or case.get("hospital")), ("First seen", incident.get("first_seen")), ("Last seen", incident.get("last_seen")), ("Affected systems", incident.get("systems")), ("Detection mechanism", f"Deterministic rules and MFAI-Core v3 over persisted evidence"), ("Rule findings", len(findings)), ("MFAI classification", representative_mfai.get("class_name")), ("Current status", incident.get("status") or case.get("status"))], styles))
    _section(story, 3, "COMPLETE EVIDENCE INVENTORY", styles)
    rows = [["Evidence ID", "Filename / Type / MIME", "Source / Collection / Collector", "Size", "SHA-256", "Integrity / Time", "Acquisition / Tools"]]
    for item in evidence: rows.append([item.get("number"), f"{item.get('filename')}\n{item.get('type')}\n{item.get('mime') or item.get('format')}", f"{item.get('source')}\n{item.get('collection_method') or 'Not recorded'}\n{item.get('collected_by') or 'Not recorded'}", f"{item.get('size', 0):,} bytes", item.get("sha256"), f"{item.get('integrity')}\n{item.get('collected')}", f"{item.get('acquisition_id') or 'None'}\n{', '.join(item.get('compatible_tools') or []) or 'No compatible tools'}"])
    story.append(_table(rows, [18*mm, 34*mm, 31*mm, 17*mm, 39*mm, 28*mm, 22*mm], styles) if evidence else Paragraph("No evidence records are available.", styles["BodyText"]))
    _section(story, 4, "FORENSIC ACQUISITION", styles)
    for item in acquisitions:
        story.append(_kv([("Acquisition ID", item.get("reference")), ("Source", f"{item.get('source')} / {item.get('source_filename')}"), ("Destination", item.get("image_filename")), ("Format", item.get("image_format")), ("Source size", item.get("source_size")), ("Image size", item.get("image_size")), ("Source SHA-256", item.get("source_sha256")), ("Image SHA-256", item.get("image_sha256")), ("Operator", item.get("operator")), ("Started / completed", f"{item.get('started')} / {item.get('completed')}"), ("Integrity verification", item.get("integrity")), ("Provenance", item.get("provenance"))], styles)); story.append(Spacer(1, 3*mm))
    if not acquisitions: story.append(Paragraph("No forensic acquisition was performed for this evidence.", styles["PdfNote"]))
    _section(story, 5, "METADATA ANALYSIS", styles)
    if metadata:
        for item in metadata:
            story.append(Paragraph(f"<b>{_safe(item.get('evidence'))} — {_safe(item.get('run'))}</b>", styles["PdfSubsection"])); important = item.get("important_metadata") or {}
            story.append(_table([["Metadata field", "Stored value"], *important.items()], [55*mm, 112*mm], styles) if important else Paragraph("No investigation-relevant metadata fields were present in the stored ExifTool result.", styles["BodyText"])); story.append(Paragraph(_safe(item.get("limitations")), styles["PdfNote"]))
    else: story.append(Paragraph("No completed ExifTool metadata result is persisted for this case.", styles["BodyText"]))
    _section(story, 6, "INCIDENT TIMELINE", styles)
    timeline_rows = [["Timestamp", "Source", "Actor", "Action / Event", "System", "Evidence", "Importance"]] + [[item.get("timestamp"), item.get("source"), item.get("username"), item.get("action") or item.get("category"), item.get("hostname") or item.get("device"), item.get("number"), item.get("severity")] for item in events[:80]]
    story.append(_table(timeline_rows, [27*mm, 25*mm, 22*mm, 36*mm, 27*mm, 24*mm, 22*mm], styles) if events else Paragraph("No completed incident timeline is available.", styles["BodyText"])); story.append(Paragraph("EVENT ACTIVITY OVER TIME", styles["PdfSubsection"])); story.append(_activity_chart(events, styles))
    _section(story, 7, "DETERMINISTIC DETECTION", styles)
    finding_rows = [["Finding ID / Rule", "Finding", "Severity", "Supporting evidence", "Status / Review"]] + [[f"{item.get('number')} / {item.get('rule')}", item.get("title"), item.get("severity"), ", ".join(item.get("evidence") or []), item.get("status")] for item in findings]
    story.append(_table(finding_rows, [28*mm, 62*mm, 20*mm, 45*mm, 28*mm], styles) if findings else Paragraph("No deterministic findings are persisted.", styles["BodyText"]))
    story.append(Paragraph("FINDINGS BY SEVERITY", styles["PdfSubsection"])); story.append(_finding_chart(findings, styles))
    _section(story, 8, "MFAI-CORE V3 ANALYSIS", styles)
    views = [item.get("mfai", {}) for item in mfai if isinstance(item, dict) and item.get("mfai")]
    if views:
        view = views[-1]
        confidence = float(view.get('softmax_score') or 0)
        story.append(_kv([("Model", "MFAI-Core v3"), ("Version", view.get("model_version")), ("Model SHA-256", view.get("model_weight_hash")), ("Architecture", "41 -> 32 -> 16 -> 8 -> 7"), ("Input feature count", 41), ("Learned parameters", "2,071"), ("Predicted class", view.get("class_name")), ("Confidence", f"{confidence*100:.2f}%"), ("Confidence flag", "High" if confidence >= .80 else "Moderate" if confidence >= .55 else "Low"), ("Human review", view.get("review_state")), ("Supporting factors", view.get("supporting_reasons")), ("Opposing factors", view.get("opposing_reasons")), ("Context", f"{view.get('context_event_count')} events; cutoff {view.get('context_cutoff')}"), ("Timestamp", view.get("prediction_timestamp"))], styles))
        class_order = ["NORMAL", "AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY", "SUSPICIOUS_EHR_ACCESS", "FILE_RANSOMWARE_ACTIVITY", "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", "SYSTEM_AVAILABILITY_INCIDENT"]
        scores = view.get("class_scores") or {}
        story.append(_table([["MFAI class", "Persisted score"], *[[label, f"{float(scores.get(label, 0))*100:.4f}%"] for label in class_order]], [125*mm, 42*mm], styles))
    else:
        story.append(Paragraph("No persisted MFAI-Core v3 analysis is available; no AI conclusion is inferred.", styles["PdfNote"]))
        class_order = ["NORMAL", "AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY", "SUSPICIOUS_EHR_ACCESS", "FILE_RANSOMWARE_ACTIVITY", "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", "SYSTEM_AVAILABILITY_INCIDENT"]
        story.append(_table([["MFAI class", "Persisted score"], *[[label, "Not available - no persisted analysis"] for label in class_order]], [95*mm, 72*mm], styles))
    story.append(Paragraph("MFAI SEVEN-CLASS SCORE GRAPH", styles["PdfSubsection"])); story.append(_mfai_chart(mfai, styles)); story.append(Paragraph("MFAI output is investigator support, not original evidence and not an autonomous declaration of intent or guilt.", styles["PdfNote"]))
    _section(story, 9, "MFAI SEQUENCE ANALYSIS", styles)
    if sequences:
        sequence_rows = [["Run", "Model / SHA-256", "Window / Features", "Time range", "Events", "Class / Confidence", "Correlation / Review"]]
        for item in sequences:
            entities = item.get("entities") or {}
            sequence_rows.append([
                item.get("run"),
                f"{item.get('model_version')}\n{item.get('model_hash')}",
                f"{entities.get('correlation_window_minutes', 'Not recorded')} minutes\n{entities.get('feature_count', 'Not recorded')} features\nmax {entities.get('maximum_events', 'Not recorded')} events",
                f"{item.get('sequence_start')}\n{item.get('sequence_end')}",
                item.get("event_count"),
                f"{item.get('predicted_class')}\n{float(item.get('confidence') or 0)*100:.2f}%",
                f"{item.get('correlation_state')}\n{float(item.get('attack_chain_probability') or 0)*100:.2f}%\n{item.get('review_state')}",
            ])
        story.append(_table(sequence_rows, [20*mm, 39*mm, 27*mm, 36*mm, 13*mm, 30*mm, 25*mm], styles))
        strongest = max(sequences, key=lambda item: float(item.get("attack_chain_probability") or 0))
        scores = strongest.get("class_scores") or {}
        story.append(Paragraph("Persisted seven-class sequence scores", styles["PdfSubsection"]))
        story.append(_table([["Class", "Score"], *[[label, f"{float(value)*100:.4f}%"] for label, value in scores.items()]], [125*mm, 42*mm], styles))
        members = strongest.get("members") or []
        story.append(Paragraph("Source-linked sequence members", styles["PdfSubsection"]))
        story.append(_table([["Position", "Event", "Evidence", "Membership", "State"], *[[row.get("position"), row.get("event"), row.get("evidence"), f"{float(row.get('probability') or 0)*100:.2f}%", row.get("state")] for row in members]], [20*mm, 38*mm, 38*mm, 32*mm, 25*mm], styles))
    else:
        story.append(Paragraph("No persisted final MFAI sequence analysis is available.", styles["PdfNote"]))
    story.append(Paragraph("Final sequence output is a governed investigator aid. It does not replace deterministic findings or human review.", styles["PdfNote"]))
    _section(story, 10, "ATTACK-CHAIN CORRELATION", styles)
    if sequences:
        strongest = max(sequences, key=lambda item: float(item.get("attack_chain_probability") or 0))
        entities = strongest.get("entities") or {}; graph = entities.get("correlation_graph") or {}
        story.append(_kv([
            ("Sequence / incident group", strongest.get("run")),
            ("Correlation state", strongest.get("correlation_state")),
            ("Correlation score", f"{float(strongest.get('attack_chain_probability') or 0)*100:.4f}%"),
            ("Correlation logic SHA-256", entities.get("correlation_logic_hash")),
            ("Predicted class", strongest.get("predicted_class")),
            ("Member event IDs", strongest.get("event_numbers")),
            ("Related evidence", strongest.get("evidence_numbers")),
            ("Related identities", entities.get("actor")),
            ("Related hosts", entities.get("host")),
            ("Related sources", entities.get("source")),
            ("Related sessions", entities.get("session")),
            ("Bridge events", entities.get("bridge_event_numbers") or f"Count: {graph.get('bridge_events', 0)}"),
            ("Human review required", strongest.get("review_required")),
            ("Human review state", strongest.get("review_state")),
        ], styles))
        links = graph.get("links") or []
        if links:
            story.append(Paragraph("Stored correlation evidence", styles["PdfSubsection"]))
            story.append(_table([["Pair", "Score", "Linked", "Temporal", "Identity", "Host", "Source", "Session", "Category", "Causal"], *[[f"{row.get('left')}->{row.get('right')}", f"{float(row.get('score') or 0):.3f}", row.get("linked"), f"{float(row.get('temporal_proximity') or 0):.2f}", f"{float(row.get('identity_overlap') or 0):.2f}", f"{float(row.get('host_overlap') or 0):.2f}", f"{float(row.get('source_overlap') or 0):.2f}", f"{float(row.get('session_overlap') or 0):.2f}", f"{float(row.get('event_category_compatibility') or 0):.2f}", f"{float(row.get('causal_order') or 0):.2f}"] for row in links[:32]]], [18*mm, 16*mm, 13*mm, 18*mm, 17*mm, 16*mm, 16*mm, 16*mm, 21*mm, 18*mm], styles))
        story.append(Paragraph("The explanation above is derived only from persisted event relationships and the frozen correlation graph diagnostics.", styles["PdfNote"]))
    else:
        story.append(Paragraph("No persisted attack-chain correlation is available.", styles["PdfNote"]))
    _section(story, 11, "FORENSIC TOOL ANALYSIS", styles)
    for item in tools:
        status = item.get("status")
        if str(status or "").upper() in {"NEEDS EVIDENCE", "NO COMPATIBLE EVIDENCE"}:
            status = "NO COMPATIBLE EVIDENCE IN THIS INVESTIGATION"
        story.append(KeepTogether([Paragraph(_safe(item.get("tool")).upper(), styles["PdfSubsection"]), _kv([("Status", status), ("Version", item.get("version")), ("Execution method", item.get("execution_method")), ("Evidence requirement", item.get("requirement")), ("Compatible evidence in this case", item.get("compatible_evidence")), ("Latest run ID", item.get("run")), ("Latest source evidence", item.get("evidence")), ("Latest evidence SHA-256", item.get("evidence_hash")), ("Latest run time", item.get("timestamp")), ("Latest operator", item.get("operator")), ("Latest findings / summary", item.get("summary")), ("Latest captured record count", item.get("result_count")), ("Limitations", item.get("limitations"))], styles)]))
        runs = item.get("runs") or []
        if runs:
            story.append(Paragraph(f"Complete persisted run history ({len(runs)} run(s))", styles["PdfSubsection"]))
            for run in runs:
                _tool_run_story(story, run, styles)
        else:
            story.append(Paragraph(
                f"No {_safe(item.get('tool'))} run is persisted for this case. {_safe(item.get('requirement'))}",
                styles["PdfNote"],
            ))
    _section(story, 12, "FORENSIC TOOL STATUS GRAPH", styles)
    story.append(Paragraph("FORENSIC TOOL ANALYSIS STATUS", styles["PdfSubsection"])); story.append(_tool_chart(tools, styles))
    _section(story, 13, "EVIDENCE DISTRIBUTION GRAPH", styles)
    story.append(_evidence_chart(evidence, styles)); counts = Counter(_evidence_group(item) for item in evidence)
    story.append(_table([["Evidence category", "Count"], *counts.items()], [120*mm, 47*mm], styles) if counts else Paragraph("No evidence records are available.", styles["BodyText"]))
    _section(story, 14, "MULTI-TOOL CORRELATION", styles)
    correlation = context.get("forensic_correlation", {}); story.append(Paragraph(_safe(correlation.get("statement") or "No accepted multi-tool correlation is recorded."), styles["PdfNote"])); accepted = correlation.get("accepted_results") or []
    if accepted: story.append(_table([["Run", "Tool", "Version", "Evidence", "Records", "Summary"], *[[i.get("run"), i.get("tool"), i.get("version"), i.get("evidence"), i.get("captured_records"), i.get("summary")] for i in accepted]], [24*mm, 25*mm, 20*mm, 25*mm, 17*mm, 56*mm], styles))
    story.append(Paragraph("Relationships are limited to persisted timeline, rule, MFAI and accepted external-tool records; absence of a record is not treated as corroboration.", styles["PdfNote"]))
    _section(story, 15, "HUMAN INVESTIGATOR REVIEW", styles)
    human = [item for item in notes if item.get("type") == "Connected Investigation Human Review"]
    if human: story.append(_table([["Decision", "Reviewer", "Timestamp", "Review note"], *[[case.get("human_review"), item.get("author"), item.get("date"), item.get("text")] for item in human]], [30*mm, 35*mm, 42*mm, 60*mm], styles))
    else: story.append(_kv([("Decision", case.get("human_review")), ("Reviewer", "Not recorded"), ("Timestamp", "Not recorded"), ("Review note", "No saved investigator review note is available.")], styles))
    _section(story, 16, "CHAIN OF CUSTODY / PROVENANCE", styles)
    audit = context.get("audit", []); rows = [["Evidence", "Action", "Actor", "Timestamp", "Details"]] + [[item.get("evidence"), item.get("action"), item.get("actor"), item.get("timestamp"), item.get("details")] for item in audit]
    story.append(_table(rows, [25*mm, 30*mm, 32*mm, 40*mm, 56*mm], styles) if audit else Paragraph("No append-only evidence custody events are available.", styles["BodyText"])); story.append(Paragraph("All evidence SHA-256 values are listed in Section 3. Derived artifact hashes are listed in Section 11. Report generation is recorded in the application and evidence manifest.", styles["PdfNote"]))
    _section(story, 17, "FINAL INVESTIGATOR CONCLUSION", styles)
    conclusion = next((item.get("text") for item in reversed(notes) if item.get("type") == "Connected Investigation Human Review"), None)
    story.append(Paragraph(_safe(conclusion or "No final investigator conclusion has been saved. Automated outputs must not be interpreted as a finding of guilt, malicious intent, or clinical impact."), styles["BodyText"]))
    _section(story, 18, "REPORT INTEGRITY", styles)
    story.append(_kv([("Report ID", meta.get("reference")), ("PDF filename", "report.pdf"), ("PDF size", "Persisted by MedForensics after finalization"), ("Generated by", meta.get("prepared_by")), ("Generated at", generated), ("PDF SHA-256", "Persisted in MedForensics and evidence_manifest.json after final PDF byte finalization"), ("Verification status", "Use VERIFY PDF INTEGRITY in MedForensics to compare the current file with the persisted SHA-256")], styles)); story.append(Paragraph("A PDF cannot truthfully contain its own final SHA-256 because inserting that hash changes the PDF bytes. MedForensics hashes the finalized file and verifies it externally without altering it.", styles["PdfNote"]))

    def footer(canvas, doc):
        canvas.saveState(); canvas.setStrokeColor(colors.HexColor("#D5E1EA")); canvas.line(18*mm, 17*mm, 192*mm, 17*mm)
        canvas.setFont("Helvetica", 8); canvas.setFillColor(STEEL); canvas.drawString(18*mm, 11*mm, f"{case.get('number')} | {meta.get('reference')} | Confidential"); canvas.drawRightString(192*mm, 11*mm, f"Page {doc.page}"); canvas.restoreState()

    SimpleDocTemplate(str(path), pagesize=A4, rightMargin=13*mm, leftMargin=13*mm, topMargin=15*mm, bottomMargin=21*mm, title=meta.get("title"), author="MedForensics AI").build(story, onFirstPage=footer, onLaterPages=footer)
