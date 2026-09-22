import json
import re

from .timestamp_utils import parse_timestamp


ALIASES = {
    "timestamp": ("timestamp", "time", "datetime", "date_time"),
    "username": ("username", "user"),
    "actor": ("actor",),
    "ip_address": ("ip_address", "ip", "source_ip"),
    "hostname": ("hostname", "host"),
    "device_id": ("device_id", "device"),
    "event_action": ("event_action", "action", "event"),
    "description": ("description", "message", "details", "event"),
    "severity": ("severity", "level"),
    "event_category": ("event_category", "category"),
    "source_system": ("source_system", "source", "system"),
}

SEVERITY_MAP = {
    "info": "Informational", "informational": "Informational", "debug": "Low",
    "low": "Low", "warn": "Medium", "warning": "Medium", "medium": "Medium",
    "error": "High", "high": "High", "critical": "Critical", "fatal": "Critical",
}

CATEGORY_MAP = {
    "authentication": "Authentication", "login": "Authentication",
    "network": "Network", "firewall": "Network", "file activity": "File Activity",
    "medical device": "Medical Device", "ehr access": "EHR Access", "system": "System",
    "malware": "Malware", "ransomware": "Malware",
    "configuration change": "Configuration Change", "configuration": "Configuration Change",
}


def first_value(record: dict, field: str):
    lowered = {str(k).strip().lower(): v for k, v in record.items() if k is not None}
    for alias in ALIASES[field]:
        value = lowered.get(alias)
        if value not in (None, ""):
            return value
    return None


def normalize_severity(value) -> str:
    return SEVERITY_MAP.get(str(value or "").strip().lower(), "Unknown")


def normalize_category(value) -> str:
    return CATEGORY_MAP.get(str(value or "").strip().lower(), "Other")


def confidence_for(timestamp, description, structured_count: int) -> float:
    if timestamp is not None and description and structured_count >= 4:
        return 1.0
    if timestamp is not None and description:
        return 0.8
    if structured_count >= 2:
        return 0.6
    return 0.4


def normalize_record(record: dict, raw_reference: str, source_type: str, fallback_source=None):
    timestamp, warnings = parse_timestamp(first_value(record, "timestamp"))
    values = {field: first_value(record, field) for field in ALIASES if field != "timestamp"}
    description = str(values["description"] or json.dumps(record, ensure_ascii=False, default=str))[:4000]
    structured_count = sum(value not in (None, "") for value in values.values())
    event = {
        "event_timestamp": timestamp,
        "source_type": source_type,
        "source_system": str(values["source_system"] or fallback_source or source_type)[:150],
        "event_category": normalize_category(values["event_category"]),
        "event_action": str(values["event_action"])[:150] if values["event_action"] else None,
        "actor": str(values["actor"])[:150] if values["actor"] else None,
        "username": str(values["username"])[:150] if values["username"] else None,
        "ip_address": str(values["ip_address"])[:45] if values["ip_address"] else None,
        "device_id": str(values["device_id"])[:150] if values["device_id"] else None,
        "hostname": str(values["hostname"])[:150] if values["hostname"] else None,
        "severity": normalize_severity(values["severity"]),
        "description": description,
        "raw_reference": raw_reference,
        "parsing_status": "Parsed",
        "confidence": confidence_for(timestamp, description, structured_count),
    }
    return event, warnings


IP_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b"
)
KV_RE = re.compile(r"\b([A-Za-z_][\w-]*)=(?:\"([^\"]*)\"|(\S+))")


def text_record(line: str) -> dict:
    record = {key: quoted or plain for key, quoted, plain in KV_RE.findall(line)}
    ip = IP_RE.search(line)
    if ip:
        record.setdefault("ip_address", ip.group(0))
    severity = re.search(r"\b(INFO|WARN(?:ING)?|ERROR|CRITICAL|DEBUG|FATAL)\b", line, re.I)
    if severity:
        record.setdefault("severity", severity.group(1))
    timestamp = re.search(r"\[?(\d{4}[-/]\d{2}[-/]\d{2}[T ]\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:?\d{2})?)\]?", line)
    if timestamp:
        record.setdefault("timestamp", timestamp.group(1))
    record["description"] = line
    return record
