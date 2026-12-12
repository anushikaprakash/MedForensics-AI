"""First-blind external evaluation for LANL and local OWASP Juice Shop data."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np

from .adapters import juice_shop_event, lanl_host_event
from .contracts import LABELS
from .correlation import build_sequences
from .inference import SequenceInferenceEngine


LANL_OFFICIAL_SOURCE = "https://csr.lanl.gov/data/2017/"
LANL_MIRROR_SOURCE = "https://huggingface.co/datasets/Taqui/lanl-cyber-datasets"
LANL_LICENSE = "CC0-style waiver: LANL waived copyright and related or neighboring rights to the extent possible under law"
LANL_FULL_FILE_SHA256 = "1108d608ff65e28735face6763c8252f6aad7b9eac0932adca4652b4cff1626e"


def _sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _evaluate_normal_sequences(engine: SequenceInferenceEngine, sequences) -> dict[str, Any]:
    if not sequences:
        raise ValueError("external evaluation requires at least one constructed sequence")
    features = np.asarray([sequence.features for sequence in sequences], dtype=np.float32)
    masks = np.asarray([sequence.mask for sequence in sequences], dtype=np.float32)
    predictions = engine.predict(features, masks)
    distribution = Counter(item["predicted_incident_class"] for item in predictions)
    normal = distribution.get("NORMAL", 0)
    total = len(predictions)
    correlated = sum(item["correlation_state"] != "NO_CORRELATED_ATTACK" for item in predictions)
    return {
        "sequence_count": total,
        "event_count": int(masks.sum()),
        "normal_recall": normal / total,
        "false_positive_rate": (total - normal) / total,
        "class_distribution": {name: distribution.get(name, 0) / total for name in LABELS},
        "correlated_attack_signal_rate_on_normal_data": correlated / total,
    }


def evaluate_lanl_prefix(
    project_root: str | Path,
    prefix_path: str | Path,
    *,
    maximum_records: int = 8_000,
    maximum_selected_events: int = 3_000,
) -> dict[str, Any]:
    """Evaluate a bounded successful-authentication subset as external normal data.

    The WLS dataset does not provide a definitive benign label for every record.
    To avoid inventing labels, this protocol selects only successful Windows
    authentication/logoff semantics and reports that limitation explicitly.
    """
    root = Path(project_root)
    source = Path(prefix_path)
    engine = SequenceInferenceEngine(root / "self_ai" / "v4" / "release_candidate")
    selected = []
    users: set[str] = set()
    hosts: set[str] = set()
    first_time = None
    last_time = None
    parsed = 0
    invalid_tail_lines = 0
    successful_ids = {4624, 4634, 4647, 4768, 4769, 4770, 4776}
    with source.open("r", encoding="utf-8", errors="ignore") as handle:
        for index, line in enumerate(handle):
            if parsed >= maximum_records or len(selected) >= maximum_selected_events:
                break
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                invalid_tail_lines += 1
                continue
            parsed += 1
            event_id = int(record.get("EventID") or 0)
            status = str(record.get("Status") or "0x0").lower()
            if event_id not in successful_ids or status not in {"", "0x0"}:
                continue
            event = lanl_host_event(record, index)
            selected.append(event)
            if event.actor:
                users.add(event.actor)
            if event.host:
                hosts.add(event.host)
            first_time = event.timestamp if first_time is None else min(first_time, event.timestamp)
            last_time = event.timestamp if last_time is None else max(last_time, event.timestamp)
    sequences = build_sequences(selected)
    metrics = _evaluate_normal_sequences(engine, sequences)
    return {
        "status": "INITIAL BLIND EXTERNAL RESULT — NO RETRAINING",
        "dataset": "LANL Unified Host and Network Data Set (bounded WLS day-01 prefix)",
        "description": "REAL ANONYMIZED ENTERPRISE DATA; not healthcare data",
        "official_source": LANL_OFFICIAL_SOURCE,
        "download_mirror": LANL_MIRROR_SOURCE,
        "license": LANL_LICENSE,
        "download_date": "2026-10-10",
        "full_logical_file_sha256_from_mirror_lfs_oid": LANL_FULL_FILE_SHA256,
        "local_prefix_sha256": _sha256(source),
        "local_prefix_bytes": source.stat().st_size,
        "selection_method": "first bounded byte range; parse complete JSON lines; first successful authentication/logoff records only; no model-output filtering",
        "parsed_records": parsed,
        "selected_events": len(selected),
        "users": len(users),
        "hosts": len(hosts),
        "selected_time_range": {
            "start": first_time.isoformat() if first_time else None,
            "end": last_time.isoformat() if last_time else None,
        },
        "invalid_or_partial_lines_skipped": invalid_tail_lines,
        "label_limitations": "The released WLS file is operational enterprise telemetry, not a complete benign ground-truth set. This bounded evaluation includes only successful authentication/logoff semantics and must not be interpreted as verified absence of adversary activity.",
        "model_hash": engine.model_hash,
        "metrics": metrics,
    }


def evaluate_juice_shop_sessions(project_root: str | Path, telemetry_path: str | Path) -> dict[str, Any]:
    root = Path(project_root)
    source = Path(telemetry_path)
    engine = SequenceInferenceEngine(root / "self_ai" / "v4" / "release_candidate")
    records = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    labels = {str(row["session_id"]): str(row["expected_behavior"]) for row in records}
    events = [juice_shop_event(row, index) for index, row in enumerate(records)]
    by_session: dict[str, list] = {}
    for event in events:
        by_session.setdefault(event.session or "unknown", []).append(event)
    sequences = [sequence for session_events in by_session.values() for sequence in build_sequences(session_events)]
    features = np.asarray([sequence.features for sequence in sequences], dtype=np.float32)
    masks = np.asarray([sequence.mask for sequence in sequences], dtype=np.float32)
    predictions = engine.predict(features, masks)
    rows = []
    for sequence, prediction in zip(sequences, predictions, strict=True):
        session = sequence.events[0].session or "unknown"
        rows.append({"session_id": session, "expected_behavior": labels[session], **prediction})
    normal_rows = [row for row in rows if row["expected_behavior"] == "NORMAL"]
    attack_rows = [row for row in rows if row["expected_behavior"] != "NORMAL"]
    normal_recall = sum(row["predicted_incident_class"] == "NORMAL" for row in normal_rows) / max(1, len(normal_rows))
    attack_recall = sum(row["correlation_state"] != "NO_CORRELATED_ATTACK" for row in attack_rows) / max(1, len(attack_rows))
    return {
        "status": "INITIAL BLIND EXTERNAL RESULT — NO RETRAINING",
        "dataset": "OWASP Juice Shop locally controlled session telemetry",
        "description": "UNSEEN LIVE APPLICATION TEST DATA; not hospital or production data",
        "source": "official v20.2.0 Windows Node 24 release bound to 127.0.0.1",
        "telemetry_sha256": _sha256(source),
        "model_hash": engine.model_hash,
        "session_count": len(by_session),
        "sequence_count": len(rows),
        "normal_sequence_recall": normal_recall,
        "attack_chain_recall": attack_recall,
        "results": rows,
    }


def write_initial_external_report(
    project_root: str | Path,
    lanl_prefix: str | Path,
    juice_telemetry: str | Path,
) -> dict[str, Any]:
    root = Path(project_root)
    output = root / "research_evidence" / "mfai_v4_external" / "initial_external_blind_evaluation.json"
    if output.exists():
        raise RuntimeError("initial external blind evaluation is immutable and already exists")
    report = {
        "lanl": evaluate_lanl_prefix(root, lanl_prefix),
        "juice_shop": evaluate_juice_shop_sessions(root, juice_telemetry),
        "training_or_selection_after_external_evaluation": False,
        "external_data_used_for_training_or_selection": False,
    }
    _write_json(output, report)
    return report
