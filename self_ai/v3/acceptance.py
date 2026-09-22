"""Post-lock, no-tuning synthetic acceptance probes for the final research build."""
from __future__ import annotations

import json
from pathlib import Path

from self_ai.src.data_generation.features import extract_features
from self_ai.v3.feature_contract import build_feature_records
from self_ai.v3.inference import MFAICoreV3


ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release" / "mfai_core_v3"
OUTPUT = Path(__file__).resolve().parent / "phase5" / "FINAL_ACCEPTANCE_SCENARIOS.json"


def event(timestamp, category, action, description, *, username="usr-accept", ip="10.240.10.8", host="accept-ws", device=None, source="acceptance-lab"):
    return {"timestamp": timestamp, "source_system": source, "observable": {"event_timestamp": timestamp, "source_system": source, "event_category": category, "event_action": action, "actor": username, "username": username, "ip_address": ip, "device_id": device, "hostname": host, "severity": "Medium", "description": description}}


SCENARIOS = (
    ("normal-routine-shift", "NORMAL", [event("2028-01-10T09:00:00Z", "Authentication", "login_success", "Routine authorized login successful."), event("2028-01-10T09:02:00Z", "EHR Access", "record_view", "Authorized clinical record view during routine shift.")]),
    ("authentication-anomaly", "AUTHENTICATION_ANOMALY", [event(f"2028-01-10T10:00:{n:02d}Z", "Authentication", "login_failed", "Repeated login failed and access denied.", ip="10.240.20.9") for n in range(8)]),
    ("authentication-control", "NORMAL", [event("2028-01-10T11:00:00Z", "Authentication", "login_failed", "Help-desk password correction recorded one failed login."), event("2028-01-10T11:02:00Z", "Authentication", "login_success", "Approved password reset; login successful.")]),
    ("network-anomaly", "NETWORK_ANOMALY", [event(f"2028-01-10T12:00:{n:02d}Z", "Network", "connection_blocked", "Firewall blocked denied connection sweep.", ip="10.240.30.7", host=f"target-{n}") for n in range(10)]),
    ("approved-network-control", "NORMAL", [event(f"2028-01-10T13:00:{n:02d}Z", "Network", "monitoring_probe", "Approved scheduled network monitoring probe.", ip="10.240.40.5", host=f"monitor-{n}") for n in range(6)]),
    ("ehr-anomaly", "SUSPICIOUS_EHR_ACCESS", [event(f"2028-01-11T01:00:{n:02d}Z", "EHR Access", "record_export", "After-hours rapid cross-department record export.", username="usr-ehr", host="ehr-gateway") for n in range(10)]),
    ("authorized-ehr-control", "NORMAL", [event(f"2028-01-10T14:00:{n:02d}Z", "EHR Access", "record_view", "Authorized high-volume clinical batch for approved care workflow.", username="svc-ehr", host="ehr-gateway") for n in range(10)]),
    ("ransomware-file-activity", "FILE_RANSOMWARE_ACTIVITY", [event(f"2028-01-10T15:00:{n:02d}Z", "File Activity", "file_rename", "Rapid file writes and extension change burst.", host="file-accept") for n in range(12)]),
    ("device-configuration-anomaly", "MEDICAL_DEVICE_CONFIGURATION_ACTIVITY", [event(f"2028-01-10T16:00:{n:02d}Z", "Medical Device", "config_change", "Unexpected device configuration change and mode_changed.", device="pump-accept", host="biomed-console") for n in range(6)]),
    ("authorized-device-maintenance", "NORMAL", [event(f"2028-01-10T17:00:{n:02d}Z", "Medical Device", "calibration_change", "Approved scheduled biomedical maintenance calibration change.", device="pump-control", host="biomed-console") for n in range(4)]),
    ("availability-incident", "SYSTEM_AVAILABILITY_INCIDENT", [event(f"2028-01-10T18:00:{n:02d}Z", "System", "service_unavailable", "Unexpected critical service unavailable after dependency failure.", host="clinical-db") for n in range(6)]),
    ("scheduled-maintenance-control", "NORMAL", [event(f"2028-01-10T19:00:{n:02d}Z", "System", "service_stopped", "Approved scheduled maintenance window service stop.", host="clinical-db") for n in range(4)]),
    ("multistage-auth", "AUTHENTICATION_ANOMALY", [event(f"2028-01-12T02:00:{n:02d}Z", "Authentication", "login_failed", "Repeated login failed and denied.", username="usr-chain", ip="10.240.90.9") for n in range(6)]),
    ("multistage-network", "NETWORK_ANOMALY", [event("2028-01-12T02:00:00Z", "Authentication", "login_failed", "Repeated login failed and denied.", username="usr-chain", ip="10.240.90.9"), event("2028-01-12T02:05:00Z", "Network", "connection_blocked", "Blocked network connection sweep after authentication failures.", username="usr-chain", ip="10.240.90.9")]),
    ("multistage-file", "FILE_RANSOMWARE_ACTIVITY", [event("2028-01-12T02:00:00Z", "Authentication", "login_failed", "Repeated login failed.", username="usr-chain", host="chain-ws"), event("2028-01-12T02:05:00Z", "Network", "connection_blocked", "Blocked network connection sweep.", username="usr-chain", host="chain-ws"), event("2028-01-12T02:10:00Z", "File Activity", "file_rename", "Rapid file writes and extension change burst.", username="usr-chain", host="chain-ws")]),
    ("multistage-availability", "SYSTEM_AVAILABILITY_INCIDENT", [event("2028-01-12T02:15:00Z", "System", "service_unavailable", "Unexpected service unavailable and dependency failure.", username="usr-chain", host="chain-ws")]),
)


def run() -> dict:
    engine = MFAICoreV3(RELEASE); results = []
    for scenario_id, expected, events in SCENARIOS:
        history = []; rows = []
        for index, source in enumerate(events):
            rows.append({"sample_id": f"{scenario_id}-{index:03d}", "observable": source["observable"], "features": extract_features(source, history)})
            history.append(source)
        features = build_feature_records(rows, [f"acceptance:{scenario_id}"] * len(rows)); output = engine.predict_feature_records(features)[-1]
        results.append({"scenario": scenario_id, "expected_research_behavior": expected, "prediction": output["predicted_class"], "confidence": output["calibrated_confidence"], "confidence_flag": output["confidence_flag"], "expected_match": output["predicted_class"] == expected, "model_hash": output["model_hash"]})
    summary = {"status": "POST-LOCK ACCEPTANCE; NO TUNING", "scenario_count": len(results), "expected_matches": sum(item["expected_match"] for item in results), "post_test_model_changes": 0, "results": results}
    OUTPUT.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"); return summary


if __name__ == "__main__": print(json.dumps(run(), sort_keys=True))

