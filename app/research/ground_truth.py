"""Independent ground-truth serialization for canonical synthetic facts."""

import hashlib
import json
from pathlib import Path


def canonical_json(data) -> bytes:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n"


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def build_ground_truth(scenario, enriched_events):
    metadata = scenario["metadata"]
    expected_events = []
    for event in enriched_events:
        fields = {
            "timestamp": event.get("timestamp"),
            "username": event.get("username"),
            "ip_address": event.get("ip_address"),
            "device_id": event.get("device_id"),
            "hostname": event.get("hostname"),
            "event_category": event.get("event_category"),
            "event_action": event.get("event_action"),
            "severity": event.get("severity"),
            "description": event.get("expected_description", event.get("description")),
        }
        expected_events.append({
            "reference_key": event["reference_key"],
            "evidence_filename": event["evidence_filename"],
            "raw_reference": event["raw_reference"],
            "fields": {key: value for key, value in fields.items() if value is not None},
        })
    expected_timeline = [
        event["reference_key"]
        for event in sorted(
            enriched_events,
            key=lambda value: (value.get("timestamp") is None, value.get("timestamp") or "", value["reference_key"]),
        )
    ]
    evidence_count = len({event["evidence_filename"] for event in enriched_events})
    return {
        "scenario_id": metadata.code,
        "scenario_version": metadata.ground_truth_version,
        "seed": scenario["seed"],
        "expected_evidence_count": evidence_count,
        "expected_events": expected_events,
        "expected_timeline": expected_timeline,
        "expected_findings": [
            {"reference_key": f"FINDING-{rule_id}", "rule_id": rule_id}
            for rule_id in scenario["expected_findings"]
        ],
        "expected_claim_results": scenario["expected_claim_results"],
        "known_absent_evidence": scenario["known_absent_evidence"],
        "notes": scenario["notes"],
    }


def write_ground_truth(path: Path, data):
    content = canonical_json(data)
    path.write_bytes(content)
    return sha256_bytes(content)

