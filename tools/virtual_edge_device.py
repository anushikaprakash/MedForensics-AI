"""Deterministic MF-EDGE/1.0 virtual source; no hardware or real network activity."""

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.edge_agent.agent import EdgeAgent  # noqa: E402
from tools.edge_agent.config import AgentConfig  # noqa: E402


SCENARIOS = {
    "normal": (
        ("device_started", "System", "Informational", "Synthetic edge device started"),
        ("heartbeat", "Availability", "Informational", "Synthetic edge heartbeat received"),
        ("authentication_success", "Authentication", "Low", "Synthetic administrator authentication succeeded"),
        ("configuration_access", "Configuration Change", "Low", "Synthetic configuration page was read"),
        ("network_status", "Network", "Informational", "Synthetic local network status remained available"),
        ("service_started", "System", "Informational", "Synthetic telemetry service started"),
        ("heartbeat", "Availability", "Informational", "Synthetic edge heartbeat received"),
        ("demo_marker", "Security", "Low", "Synthetic forensic demonstration marker"),
        ("device_warning", "Medical Device", "Medium", "Synthetic device warning generated for forensic demonstration"),
        ("device_stopped", "System", "Informational", "Synthetic edge device stopped"),
    ),
    "auth": (
        ("device_started", "System", "Informational", "Synthetic edge device started"),
        ("authentication_failure", "Authentication", "Medium", "Synthetic login authentication attempt failed"),
        ("authentication_failure", "Authentication", "Medium", "Synthetic login authentication attempt failed"),
        ("authentication_failure", "Authentication", "High", "Synthetic login authentication attempt failed"),
        ("authentication_failure", "Authentication", "High", "Synthetic login authentication attempt failed"),
        ("authentication_failure", "Authentication", "High", "Synthetic login authentication attempt failed"),
        ("authentication_success", "Authentication", "Medium", "Synthetic login authentication succeeded after failures"),
        ("heartbeat", "Availability", "Informational", "Synthetic edge heartbeat received"),
        ("demo_marker", "Security", "Low", "Synthetic authentication demo marker"),
        ("device_stopped", "System", "Informational", "Synthetic edge device stopped"),
    ),
    "config": (
        ("device_started", "System", "Informational", "Synthetic edge device started"),
        ("configuration_access", "Configuration Change", "Low", "Synthetic configuration was accessed"),
        ("configuration_change", "Configuration Change", "High", "Synthetic security configuration changed"),
        ("configuration_change", "Configuration Change", "High", "Synthetic audit configuration changed"),
        ("device_warning", "Medical Device", "Medium", "Synthetic configuration warning"),
        ("service_stopped", "System", "Medium", "Synthetic telemetry service stopped"),
        ("service_started", "System", "Low", "Synthetic telemetry service restarted"),
        ("heartbeat", "Availability", "Informational", "Synthetic edge heartbeat received"),
        ("demo_marker", "Security", "Low", "Synthetic configuration demo marker"),
        ("device_stopped", "System", "Informational", "Synthetic edge device stopped"),
    ),
    "ransomware-context": (
        ("device_started", "System", "Informational", "Synthetic edge device started"),
        ("authentication_failure", "Authentication", "High", "Synthetic privileged authentication failed"),
        ("service_stopped", "Availability", "High", "Synthetic audit service became unavailable"),
        ("configuration_change", "Configuration Change", "Critical", "Synthetic logging configuration changed unexpectedly"),
        ("network_status", "Network", "High", "Synthetic network warning context observed"),
        ("device_warning", "Medical Device", "High", "Synthetic operational security warning"),
        ("service_started", "System", "Medium", "Synthetic recovery service started"),
        ("heartbeat", "Availability", "Informational", "Synthetic edge heartbeat received"),
        ("demo_marker", "Security", "High", "Synthetic ransomware-context marker only; no malware was executed"),
        ("device_stopped", "System", "Informational", "Synthetic edge device stopped"),
    ),
    "network-warning": (
        ("device_started", "System", "Informational", "Synthetic edge device started"),
        ("network_status", "Network", "Medium", "Synthetic network status warning"),
        ("network_status", "Network", "High", "Synthetic repeated connection warning"),
        ("device_warning", "Medical Device", "Medium", "Synthetic connectivity warning"),
        ("heartbeat", "Availability", "Informational", "Synthetic edge heartbeat received"),
        ("network_status", "Network", "High", "Synthetic gateway warning context"),
        ("service_stopped", "Availability", "High", "Synthetic network service stopped"),
        ("service_started", "System", "Medium", "Synthetic network service restarted"),
        ("demo_marker", "Security", "Low", "Synthetic network demo marker"),
        ("device_stopped", "System", "Informational", "Synthetic edge device stopped"),
    ),
}


def generate_events(scenario="normal"):
    for sequence, (event_type, category, severity, message) in enumerate(SCENARIOS[scenario], 1):
        yield {
            "protocol": "MF-EDGE/1.0",
            "sequence": sequence,
            "device_uptime_ms": sequence * 1_000,
            "event_type": event_type,
            "category": category,
            "severity": severity,
            "message": message,
            "metadata": {"demo": True, "scenario": scenario},
        }


def main():
    parser = argparse.ArgumentParser(description="Generate safe synthetic MF-EDGE/1.0 telemetry")
    parser.add_argument("--scenario", choices=tuple(SCENARIOS), default="normal")
    parser.add_argument("--forward", action="store_true", help="Forward through the local token-authenticated gateway")
    args = parser.parse_args()
    events = list(generate_events(args.scenario))
    if args.forward:
        agent = EdgeAgent(AgentConfig.from_environment())
        for event in events:
            result = agent.forward_event(event)
            print(f"Accepted sequence {result['sequence']} as {result['event_identifier']}")
    else:
        for event in events:
            print(json.dumps(event, separators=(",", ":"), sort_keys=True))


if __name__ == "__main__":
    main()
