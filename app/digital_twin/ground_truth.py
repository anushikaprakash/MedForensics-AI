"""Protected Phase 6 experiment truth for deterministic Digital Twin runs."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
from collections.abc import Mapping, Sequence

from app.extensions import db
from app.security.audit import record_event

from .foundation import MeridianDomain
from .models import GroundTruthManifest


MANIFEST_SCHEMA_VERSION = "1.0"
PROHIBITED_TRUTH_FIELDS = frozenset({
    "answer", "attack_label", "expected_class", "expected_label",
    "expected_prediction", "expected_rule", "ground_truth", "is_attack",
    "is_malicious", "malicious", "ransomware", "scenario_label",
    "scenario_truth", "target", "target_class", "target_label", "truth_label",
})
EXPECTED_SOURCE_CATEGORIES = frozenset({
    "authentication", "device telemetry", "ehr audit", "file activity",
    "firewall/network", "system/security",
})


class GroundTruthError(RuntimeError):
    pass


def canonical_manifest_bytes(content: dict) -> bytes:
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def manifest_digest(content: dict) -> str:
    # The database/run link is traceability, not scenario truth. Excluding it lets
    # independently created runs with identical stable inputs verify equivalently.
    stable_truth = {key: value for key, value in content.items() if key != "run_reference"}
    return hashlib.sha256(canonical_manifest_bytes(stable_truth)).hexdigest()


def _scan_keys(value, path="event"):
    if isinstance(value, Mapping):
        for key, child in value.items():
            normalized = str(key).strip().lower().replace("-", "_").replace(" ", "_")
            if normalized in PROHIBITED_TRUTH_FIELDS:
                raise GroundTruthError(f"Prohibited truth field at {path}.{key}.")
            _scan_keys(child, f"{path}.{key}")
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        for index, child in enumerate(value):
            _scan_keys(child, f"{path}[{index}]")


def assert_evidence_events_are_truth_free(events) -> None:
    for index, event in enumerate(events):
        _scan_keys(event, f"events[{index}]")


TRUTH_SPECS = {
    "SCN-NORMAL-001": dict(
        truth_category="NO_INTENTIONAL_CYBER_INCIDENT",
        anomalies=[], actions=[], sources=[], conclusion="No incident was injected; harmless baseline operational noise may still occur.",
    ),
    "SCN-RANSOMWARE-001": dict(
        truth_category="RANSOMWARE_LIKE_SYNTHETIC_INCIDENT",
        anomalies=["AUTHENTICATION_ANOMALY", "NETWORK_ANOMALY", "ABNORMAL_FILE_ACTIVITY", "AVAILABILITY_OR_SECURITY_SERVICE_ANOMALY"],
        actions=["AUTH_FAILURE", "SUSPICIOUS_AUTH_SUCCESS", "UNUSUAL_INTERNAL_CONNECTION", "FILE_ENUMERATION_INDICATOR", "FILE_MODIFICATION_INDICATOR", "SECURITY_SERVICE_STATE_INDICATOR", "AVAILABILITY_DEGRADATION_INDICATOR"],
        sources=["authentication", "firewall/network", "file activity", "system/security"],
        conclusion="RANSOMWARE-LIKE SYNTHETIC INCIDENT; telemetry indicators only, with no malware or encryption executed.",
    ),
    "SCN-EHR-ACCESS-001": dict(truth_category="UNAUTHORIZED_EHR_ACCESS_LIKE_TELEMETRY", anomalies=["EHR_ACCESS_CONTEXT_ANOMALY", "EHR_ACCESS_VOLUME_ANOMALY", "EHR_ACCESS_TIME_ANOMALY"], actions=["SESSION_CONTEXT_MISMATCH", "EHR_BULK_READ", "ACCESS_WINDOW_ANOMALY"], sources=["authentication", "ehr audit"], conclusion="Fictional record-access telemetry outside the identity's normal context; no patient data."),
    "SCN-CREDENTIAL-001": dict(truth_category="CREDENTIAL_COMPROMISE_LIKE_TELEMETRY", anomalies=["AUTHENTICATION_ANOMALY", "WORKSTATION_CONTEXT_ANOMALY", "ACCESS_PROFILE_ANOMALY"], actions=["AUTH_FAILURE", "SUSPICIOUS_AUTH_SUCCESS", "WORKSTATION_CONTEXT_MISMATCH", "OUT_OF_PROFILE_ACCESS"], sources=["authentication", "system/security"], conclusion="Telemetry consistent with credential compromise; no real credential was stolen."),
    "SCN-INSIDER-001": dict(truth_category="INSIDER_MISUSE_LIKE_BEHAVIOUR", anomalies=["EHR_ACCESS_VOLUME_ANOMALY", "CROSS_DEPARTMENT_ACCESS_ANOMALY"], actions=["VALID_AUTHENTICATION", "NORMAL_RESOURCE_ACCESS", "HIGH_VOLUME_ACCESS", "CROSS_DEPARTMENT_ACCESS"], sources=["authentication", "ehr audit"], conclusion="Controlled simulation intent only; forensic intent or guilt is not established."),
    "SCN-NETWORK-001": dict(truth_category="NETWORK_INTRUSION_LIKE_TELEMETRY", anomalies=["NETWORK_CONNECTION_PATTERN_ANOMALY", "NETWORK_SEGMENT_ANOMALY"], actions=["CONNECTION_ATTEMPT_INDICATOR", "CONNECTION_BLOCKED", "CONNECTION_ALLOWED_AFTER_FAILURES", "UNEXPECTED_SEGMENT_ACCESS"], sources=["firewall/network"], conclusion="Synthetic connection and policy indicators only; no exploit, scan, socket, or packet was executed."),
    "SCN-DEVICE-001": dict(truth_category="MEDICAL_DEVICE_CONFIGURATION_TAMPERING_LIKE_TELEMETRY", anomalies=["DEVICE_MANAGEMENT_ACCESS_ANOMALY", "DEVICE_CONFIGURATION_ANOMALY", "DEVICE_INTEGRITY_ANOMALY"], actions=["MANAGEMENT_ACCESS_INDICATOR", "CONFIG_CHANGE_INDICATOR", "CHECKSUM_MISMATCH_INDICATOR", "DEVICE_RECONNECT", "DEVICE_SECURITY_ALERT"], sources=["device telemetry", "system/security"], conclusion="Simulated device indicators only; no physical device, treatment, or patient outcome."),
    "SCN-EXFILTRATION-001": dict(truth_category="EXFILTRATION_LIKE_SYNTHETIC_TELEMETRY", anomalies=["ABNORMAL_FILE_ACTIVITY", "OUTBOUND_TRANSFER_VOLUME_ANOMALY"], actions=["HIGH_VOLUME_FILE_READ", "ARCHIVE_CREATION_INDICATOR", "OUTBOUND_TRANSFER_INDICATOR", "FIREWALL_ALERT"], sources=["file activity", "firewall/network"], conclusion="EXFILTRATION-LIKE SYNTHETIC TELEMETRY; no archive was created and no data left a network."),
    "SCN-AMBIGUOUS-001": dict(truth_category="INTENTIONALLY_AMBIGUOUS_ACTIVITY", anomalies=["LIMITED_AUTHENTICATION_ANOMALY", "COLLECTION_GAP"], actions=["AUTH_FAILURE", "AUTH_SUCCESS", "MILD_CONTEXT_ANOMALY", "TELEMETRY_GAP"], sources=["authentication", "system/security"], conclusion="Suspicious but intentionally incomplete evidence; definitive incident classification is unsupported and investigator uncertainty is appropriate."),
    "SCN-CONFLICT-001": dict(truth_category="INTENTIONALLY_CONFLICTING_EVIDENCE", anomalies=["SOURCE_CONTRADICTION", "COLLECTION_GAP"], actions=["AUTH_LOGIN_SUCCESS", "WORKSTATION_OFFLINE_INDICATOR", "FIREWALL_SESSION_ALLOWED", "APPLICATION_ACTIVITY_ABSENT"], sources=["authentication", "firewall/network", "system/security"], conclusion="Independent sources intentionally contradict; both accounts remain preserved and uncertainty is expected.", conflict_pairs=[["AUTH_LOGIN_SUCCESS", "WORKSTATION_OFFLINE_INDICATOR"], ["FIREWALL_SESSION_ALLOWED", "APPLICATION_ACTIVITY_ABSENT"]]),
}


def _base_content(run, control: dict, spec: dict) -> dict:
    start = run.simulation_start.astimezone(timezone.utc)
    offset = int(control.get("incident_offset_seconds", 0))
    return {
        "manifest_schema_version": MANIFEST_SCHEMA_VERSION,
        "run_reference": run.session_reference,
        "scenario_id": run.scenario_code,
        "scenario_version": run.scenario_version,
        "seed": run.random_seed,
        "generator_version": run.generator_version,
        "domain_version": run.domain_version,
        "domain_fingerprint": run.domain_fingerprint,
        "truth_category": spec["truth_category"],
        "expected_anomaly_categories": sorted(spec["anomalies"]),
        "expected_event_categories": sorted(spec["actions"]),
        "expected_source_categories": sorted(spec["sources"]),
        "affected_synthetic_entities": {
            "users": sorted(filter(None, [control.get("target_user_id")])),
            "systems": sorted(filter(None, [control.get("target_system_id")])),
            "workstations": [], "devices": sorted(filter(None, [control.get("target_device_id")])),
        },
        "expected_temporal_window": {
            "start": (start + timedelta(seconds=offset)).isoformat(),
            "end": (start + timedelta(seconds=offset)).isoformat(),
        },
        "interpretation": spec["conclusion"],
        "ambiguity": run.scenario_code == "SCN-AMBIGUOUS-001",
        "deliberate_conflicts": spec.get("conflict_pairs", []),
        "limitations": ["Synthetic cybersecurity telemetry only.", "Neutral expected-anomaly vocabulary is not an asserted ML-label mapping."],
    }


def create_manifest_draft(run, control: dict, actor=None) -> GroundTruthManifest:
    if run.ground_truth_manifest is not None:
        raise GroundTruthError("This simulation run already has a ground-truth manifest.")
    spec = TRUTH_SPECS.get(run.scenario_code)
    if spec is None and run.run_mode == "Normal Baseline":
        spec = TRUTH_SPECS["SCN-NORMAL-001"]
    if spec is None:
        raise GroundTruthError("No Phase 6 truth definition exists for this run.")
    content = _base_content(run, control, spec)
    manifest = GroundTruthManifest(
        manifest_reference=f"GTM-{run.session_reference}", simulation_session_id=run.id,
        schema_version=MANIFEST_SCHEMA_VERSION, scenario_id=run.scenario_code,
        scenario_version=run.scenario_version, generator_version=run.generator_version,
        domain_version=run.domain_version, truth_json=json.dumps(content, sort_keys=True, separators=(",", ":")),
        status="DRAFT",
    )
    db.session.add(manifest); db.session.commit()
    record_event("Ground-truth manifest created", "Digital Twin", user=actor,
                 target_type="GroundTruthManifest", target_id=manifest.id,
                 target_reference=manifest.manifest_reference,
                 details={"run_reference": run.session_reference, "schema_version": MANIFEST_SCHEMA_VERSION})
    return manifest


def finalize_manifest(manifest, events, actor=None):
    if manifest.status != "DRAFT":
        raise GroundTruthError("Only a draft manifest can be finalized.")
    assert_evidence_events_are_truth_free(events)
    content = json.loads(manifest.truth_json)
    expected = set(content["expected_event_categories"])
    relevant = [row for row in events if row.get("action") in expected]
    if expected and not relevant:
        raise GroundTruthError("Generated events do not contain the declared scenario milestones.")
    if relevant:
        content["expected_temporal_window"] = {
            "start": min(row["timestamp"] for row in relevant).astimezone(timezone.utc).isoformat(),
            "end": max(row["timestamp"] for row in relevant).astimezone(timezone.utc).isoformat(),
        }
        entity = content["affected_synthetic_entities"]
        entity["workstations"] = sorted({row["source_id"] for row in relevant if row.get("source_type") == "Workstation"})
        entity["systems"] = sorted(set(entity["systems"]) | {row["target_system_id"] for row in relevant if row.get("target_system_id")})
    validate_manifest_content(content, MeridianDomain(manifest.session.hospital))
    manifest.truth_json = json.dumps(content, sort_keys=True, separators=(",", ":"))
    manifest.integrity_sha256 = manifest_digest(content)
    manifest.status = "FINALIZED"; manifest.finalized_at = datetime.now(timezone.utc)
    db.session.commit()
    record_event("Ground-truth manifest finalized", "Digital Twin", user=actor,
                 target_type="GroundTruthManifest", target_id=manifest.id,
                 target_reference=manifest.manifest_reference,
                 details={"run_reference": manifest.session.session_reference, "integrity_sha256": manifest.integrity_sha256})
    return manifest


def discard_draft_manifest(run):
    manifest = run.ground_truth_manifest
    if manifest is not None and manifest.status == "DRAFT":
        db.session.delete(manifest); db.session.commit()


def validate_manifest_content(content, domain=None):
    domain_data = (domain or MeridianDomain()).manifest()
    valid = {
        "users": {row["id"] for row in domain_data["users"]},
        "systems": {row["id"] for row in domain_data["systems"]},
        "workstations": {row["id"] for row in domain_data["workstations"]},
        "devices": {row["id"] for row in domain_data["devices"]},
    }
    for kind, identifiers in content["affected_synthetic_entities"].items():
        if not set(identifiers) <= valid[kind]:
            raise GroundTruthError(f"Manifest references an unknown synthetic {kind} identifier.")
    if not set(content["expected_source_categories"]) <= EXPECTED_SOURCE_CATEGORIES:
        raise GroundTruthError("Manifest references an unsupported source category.")


def protected_manifest(manifest, actor, *, audit=True) -> dict:
    if actor is None or getattr(actor, "role", None) not in {"Administrator", "Reviewer", "Auditor"}:
        raise PermissionError("Ground truth is restricted to evaluation roles.")
    if manifest.status != "FINALIZED":
        raise GroundTruthError("Ground truth is not finalized.")
    if audit:
        record_event("Ground truth viewed", "Digital Twin", user=actor,
                     target_type="GroundTruthManifest", target_id=manifest.id,
                     target_reference=manifest.manifest_reference,
                     details={"run_reference": manifest.session.session_reference})
    return {"manifest_reference": manifest.manifest_reference, "status": manifest.status,
            "integrity_sha256": manifest.integrity_sha256, "content": json.loads(manifest.truth_json)}


def verify_manifest(manifest, actor=None) -> bool:
    matches = manifest.status == "FINALIZED" and manifest.integrity_sha256 == manifest_digest(json.loads(manifest.truth_json))
    record_event("Ground-truth manifest verified", "Digital Twin", "Success" if matches else "Failed",
                 user=actor, target_type="GroundTruthManifest", target_id=manifest.id,
                 target_reference=manifest.manifest_reference,
                 details={"run_reference": manifest.session.session_reference, "matches": matches})
    return matches
